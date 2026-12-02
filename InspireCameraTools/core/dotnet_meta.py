"""机身拍照键补丁的启发式定位（.NET 元数据 + IL 字节模式）。

不依赖 EasiCamera 版本号/文件哈希白名单：解析 ``EasiCamera.Communication.dll`` 的
.NET 元数据，找到 ``RemotingNotifyCamera`` 的 ``_needNotify`` 字段 token，
再扫描 IL 中 ``ldarg.0; ldc.i4.0; stfld <_needNotify>; ...`` 的字节模式，
直接定位 ``TimerOnTick`` 里的 ``ldc.i4.0``（0x16）并改为 ``ldc.i4.1``（0x17）。

生产路径不读取任何版本号/哈希列表：任意版本只要 .NET 字段名/IL 结构相似即可识别并修补；
四个代表性版本仅作为测试样本（tests/test_remote_key.py）。
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

#: 生产代码不维护版本号/哈希样本列表；版本号只用作界面展示，定位完全走启发式。
#: 回归测试的四个代表性版本样本放在 tests/test_remote_key.py 的 REGRESSION_SAMPLES 中。

#: 目标字段名（优先精确；找不到时用包含匹配，兼容改名/混淆）
FIELD_NAME = "_needNotify"
FIELD_NAME_CONTAINS = "neednotify"


@dataclass
class PatchTarget:
    """启发式定位到的补丁点。"""

    offset: int = 0  # 文件中 ldc.i4.0 字节的偏移
    field_token: int = 0
    patched: bool = False  # 当前是否已经是 ldc.i4.1
    mode: str = ""  # metadata | structure


# ---------------------------------------------------------------------------
# 极简 PE + .NET 元数据解析（只解析到 Field 表，足够拿字段 token）
# ---------------------------------------------------------------------------
def _u16(b: bytes, off: int) -> int:
    return struct.unpack_from("<H", b, off)[0]


def _u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def _u64(b: bytes, off: int) -> int:
    return struct.unpack_from("<Q", b, off)[0]


def _rva_to_offset(data: bytes, rva: int) -> int | None:
    """PE 节表：RVA → 文件偏移。"""
    try:
        if data[:2] != b"MZ":
            return None
        pe = _u32(data, 0x3C)
        if data[pe:pe + 4] != b"PE\0\0":
            return None
        coff = pe + 4
        sections = _u16(data, coff + 2)
        optional_size = _u16(data, coff + 16)
        optional = coff + 20
        for index in range(sections):
            header = optional + optional_size + index * 40
            virtual_size = _u32(data, header + 8)
            virtual_address = _u32(data, header + 12)
            raw_size = _u32(data, header + 16)
            raw_ptr = _u32(data, header + 20)
            size = max(virtual_size, raw_size)
            if virtual_address <= rva < virtual_address + size:
                return raw_ptr + (rva - virtual_address)
    except (struct.error, IndexError):
        return None
    return None


def _load_metadata_streams(data: bytes) -> tuple[bytes, int] | None:
    """返回 (#~ 表流, #Strings 字符串堆) 的绝对切片。"""
    try:
        pe = _u32(data, 0x3C)
        coff = pe + 4
        optional_size = _u16(data, coff + 16)
        optional = coff + 20
        magic = _u16(data, optional)
        directories = optional + (96 if magic == 0x10B else 112)
        cli_rva = _u32(data, directories + 14 * 8)
        cli_offset = _rva_to_offset(data, cli_rva)
        if not cli_offset:
            return None
        metadata_rva = _u32(data, cli_offset + 8)
        metadata_offset = _rva_to_offset(data, metadata_rva)
        if not metadata_offset or data[metadata_offset:metadata_offset + 4] != b"BSJB":
            return None
        version_length = _u32(data, metadata_offset + 12)
        pos = metadata_offset + 16 + ((version_length + 3) & ~3)
        flags = _u16(data, pos)  # noqa: F841 - 只用于跳过
        streams = _u16(data, pos + 2)
        pos += 4
        found: dict[str, tuple[int, int]] = {}
        for _ in range(streams):
            stream_offset = _u32(data, pos)
            stream_size = _u32(data, pos + 4)
            pos += 8
            end = data.index(b"\0", pos)
            name = data[pos:end].decode("ascii", "ignore")
            pos = end + 1
            pos += (-pos) % 4
            found[name] = (metadata_offset + stream_offset, stream_size)
        table = found.get("#~") or found.get("#-")
        strings = found.get("#Strings")
        if table is None or strings is None:
            return None
        return data[table[0]:table[0] + table[1]], data[strings[0]:strings[0] + strings[1]]
    except (struct.error, IndexError, ValueError):
        return None


def _table_row_sizes(data: bytes, pos: int, heap_sizes: int, rows: dict[int, int]) -> dict[int, int]:
    """计算 0x00~0x04 表行大小（用于跳过前面的表找到 Field 表）。"""

    def simple(table_id: int) -> int:
        return 4 if rows.get(table_id, 0) > 0xFFFF else 2

    def coded(tables: list[int], bits: int) -> int:
        return 4 if max(rows.get(t, 0) for t in tables) >= (1 << (16 - bits)) else 2

    string_size = 4 if heap_sizes & 0x01 else 2
    guid_size = 4 if heap_sizes & 0x02 else 2
    blob_size = 4 if heap_sizes & 0x04 else 2
    type_def_or_ref = coded([0x02, 0x01, 0x1B], 2)
    resolution_scope = coded([0x00, 0x1A, 0x23, 0x01], 2)
    sizes = {
        0x00: 2 + string_size + 3 * guid_size,  # Module
        0x01: resolution_scope + 2 * string_size,  # TypeRef
        0x02: 4 + 2 * string_size + type_def_or_ref + simple(0x04) + simple(0x06),  # TypeDef
        0x03: simple(0x04),  # FieldPtr
        0x04: 2 + string_size + blob_size,  # Field
    }
    return sizes


def _find_field_in_metadata(table_stream: bytes, strings: bytes, field_name: str) -> int | None:
    """解析 Field 表，返回字段 token（0x04xxxxxx）；找不到返回 None。"""
    try:
        pos = 0
        pos += 4  # reserved
        pos += 2  # major/minor
        heap_sizes = table_stream[pos]
        pos += 2  # heap_sizes + reserved
        valid = _u64(table_stream, pos)
        pos += 8
        pos += 8  # sorted
        rows: dict[int, int] = {}
        for table_id in range(64):
            if valid & (1 << table_id):
                rows[table_id] = _u32(table_stream, pos)
                pos += 4
        sizes = _table_row_sizes(table_stream, pos, heap_sizes, rows)
        # 跳过 0x00~0x03 表，定位 0x04 Field 表数据
        for table_id in range(0x04):
            pos += sizes.get(table_id, 0) * rows.get(table_id, 0)
        field_rows = rows.get(0x04, 0)
        if field_rows <= 0:
            return None
        row_size = sizes[0x04]
        string_size = 4 if heap_sizes & 0x01 else 2
        field_name_offset = 2  # Flags(2) 之后
        candidates: list[tuple[int, str]] = []
        for rid in range(1, field_rows + 1):
            row = pos + (rid - 1) * row_size
            name_index = _u32(table_stream, row + field_name_offset) if string_size == 4 else _u16(
                table_stream, row + field_name_offset
            )
            name = _strings_read(strings, name_index)
            candidates.append((rid, name))
        for rid, name in candidates:
            if name == field_name:
                return 0x04000000 | rid
        for rid, name in candidates:
            if FIELD_NAME_CONTAINS in name.lower():
                return 0x04000000 | rid
    except (struct.error, IndexError):
        return None
    return None


def _strings_read(strings: bytes, index: int) -> str:
    if index >= len(strings):
        return ""
    end = strings.find(b"\0", index)
    if end < 0:
        end = len(strings)
    return strings[index:end].decode("utf-8", "ignore")


# ---------------------------------------------------------------------------
# 启发式定位
# ---------------------------------------------------------------------------
def locate_target(data: bytes) -> PatchTarget | None:
    """在 DLL 字节中定位 TimerOnTick 的 ldc.i4.0→ldc.i4.1 补丁点。"""
    token: int | None = None
    mode = ""
    streams = _load_metadata_streams(data)
    if streams is not None:
        token = _find_field_in_metadata(streams[0], streams[1], FIELD_NAME)
        if token:
            mode = "metadata"
    if token is None:
        return _locate_by_structure(data)
    for value, patched in ((0x16, False), (0x17, True)):
        pattern = bytes((0x02, value, 0x7D)) + struct.pack("<I", token)
        start = 0
        while True:
            index = data.find(pattern, start)
            if index < 0:
                break
            start = index + 1
            # 校验是 TimerOnTick 形态：ldarg.0; ldc.i4.x; stfld _needNotify; ldarg.0; ldfld _timer; callvirt Timer.Stop
            # 构造函数的字段初始化形态是 ... stfld _needNotify; ldarg.0; call base..ctor，紧邻不是 02 7B
            if data[index + 7:index + 9] != b"\x02\x7B":
                continue
            if index + 14 > len(data) or data[index + 13] != 0x6F:
                continue
            return PatchTarget(offset=index + 1, field_token=token, patched=patched, mode=mode)
    return None


def _locate_by_structure(data: bytes) -> PatchTarget | None:
    """元数据解析失败时的兜底：按 IL 结构找唯一候选。

    形态：``02 16 7D <token> 02 7B <token> 6F .... [2A]``（TimerOnTick 很小，通常 13~24 字节）。
    """
    candidates: list[PatchTarget] = []
    start = 0
    while True:
        index = data.find(b"\x02\x16\x7D", start)
        if index < 0:
            break
        start = index + 1
        if data[index + 7:index + 9] != b"\x02\x7B":
            continue
        if index + 14 > len(data) or data[index + 13] != 0x6F:
            continue
        window = data[index:index + 40]
        if b"\x2A" not in window:
            continue
        token = _u32(data, index + 3)
        candidates.append(PatchTarget(offset=index + 1, field_token=token, patched=False, mode="structure"))
    if len(candidates) == 1:
        return candidates[0]
    return None


def locate_patched_target(data: bytes) -> PatchTarget | None:
    """检测是否已经是补丁状态（ldc.i4.1）。"""
    target = locate_target(data)
    if target is not None and target.patched:
        return target
    # 元数据找到字段 token 但未找到 0x16：尝试 0x17
    streams = _load_metadata_streams(data)
    if streams is not None:
        token = _find_field_in_metadata(streams[0], streams[1], FIELD_NAME)
        if token:
            pattern = bytes((0x02, 0x17, 0x7D)) + struct.pack("<I", token)
            start = 0
            while True:
                index = data.find(pattern, start)
                if index < 0:
                    break
                start = index + 1
                if data[index + 7:index + 9] != b"\x02\x7B":
                    continue
                if index + 14 > len(data) or data[index + 13] != 0x6F:
                    continue
                return PatchTarget(offset=index + 1, field_token=token, patched=True, mode="metadata")
    return None


# ---------------------------------------------------------------------------
# 目标 2：EasiCamera.Business.dll —— HandleCameraHidMessage 的「HID 已注册」早退门控
# ---------------------------------------------------------------------------
#: 目标文件（Main 目录下，与 Communication.dll 同目录）
HID_GATE_FILE = "EasiCamera.Business.dll"
#: brfalse.s（条件成立才跳过 ret）→ br.s（无条件跳过 ret）
HID_GATE_ORIGINAL = 0x2C
HID_GATE_PATCHED = 0x2B


@dataclass
class HidGateTarget:
    """启发式定位到的「HID 已注册就不再处理 Remoting 通知」门控。"""

    offset: int = 0  # 文件中 brfalse.s 操作码的偏移
    field_token: int = 0  # 「是否已注册 HID」字段 token
    pid_field_token: int = 0  # 紧随其后的 pid 字段 token（结构校验用）
    patched: bool = False  # 当前是否已经是 br.s


def locate_hid_gate(data: bytes) -> HidGateTarget | None:
    """定位 ``CommonHidComponent.HandleCameraHidMessage`` 开头的注册门控（不依赖版本号）。

    ILSpy 反编译 2.0.10.4229 / 2.1.0.4419 均为::

        02 7B <bool 字段> 2C 01 2A 03 02 7B <pid 字段> 33
        ldarg.0; ldfld <已注册>; brfalse.s +1; ret; ldarg.1; ldarg.0; ldfld <pid>; bne.un.s

    ``HidDeviceCommunication.RegisterHidDevice`` 成功时该 bool 为真，方法**直接 return**，
    Remoting 通知被静默丢弃（``Notify`` 仍返回 true）。把 ``brfalse.s`` (0x2C) 改成
    ``br.s`` (0x2B) 即无条件跳过 ret，让通知也能进入拍照分发；等长 1 字节替换。
    """
    candidates: list[HidGateTarget] = []
    start = 0
    while True:
        index = data.find(b"\x02\x7B", start)
        if index < 0 or index + 18 > len(data):
            break
        start = index + 1
        window = data[index:index + 18]
        if window[6] not in (HID_GATE_ORIGINAL, HID_GATE_PATCHED):
            continue
        if window[7] != 0x01 or window[8] != 0x2A:  # brfalse.s +1; ret
            continue
        if window[9] != 0x03 or window[10] != 0x02 or window[11] != 0x7B:  # ldarg.1; ldarg.0; ldfld
            continue
        if window[16] != 0x33:  # bne.un.s（pid 比较）
            continue
        field_token = _u32(data, index + 2)
        pid_field_token = _u32(data, index + 12)
        if (field_token >> 24) != 0x04 or (pid_field_token >> 24) != 0x04:
            continue
        candidates.append(
            HidGateTarget(
                offset=index + 6,
                field_token=field_token,
                pid_field_token=pid_field_token,
                patched=window[6] == HID_GATE_PATCHED,
            )
        )
    if len(candidates) != 1:
        return None
    return candidates[0]


# ---------------------------------------------------------------------------
# 目标 2 辅助：从 Business.dll 的构造函数常量里读出 EasiCamera 支持的 HID PID 列表
# ---------------------------------------------------------------------------
def find_hid_component_pids(data: bytes) -> list[int]:
    """扫描 ``new CommonHidComponent(8183, <pid>)`` 的 IL 常量，返回 PID 列表。

    ``CameraService.CreateCameraController`` 里每个希沃机型都会 ``ldc.i4 8183`` +
    ``ldc.i4 <pid>`` + ``newobj CommonHidComponent``。广播 Key5 时用这份列表可以覆盖
    EasiCamera 实际支持的 PID，不依赖 hid.MODELS 是否登记了该机型。
    """
    vid_bytes = struct.pack("<I", 8183)  # 0x1FF7
    pids: set[int] = set()
    needle = b"\x20" + vid_bytes
    start = 0
    while True:
        index = data.find(needle, start)
        if index < 0:
            break
        start = index + 1
        pos = index + 5
        if pos >= len(data):
            break
        opcode = data[pos]
        try:
            if opcode == 0x20:
                value = _u32(data, pos + 1)
                pos += 5
            elif opcode == 0x1F:
                value = struct.unpack_from("<b", data, pos + 1)[0]
                pos += 2
            elif 0x16 <= opcode <= 0x1E:
                value = opcode - 0x16
                pos += 1
            else:
                continue
        except struct.error:
            continue
        if data[pos:pos + 1] != b"\x73":  # newobj
            continue
        if 0 < value <= 0xFFFF:
            pids.add(int(value))
    return sorted(pids)
