"""硬件锚点：机器码（SMBIOS）与磁盘锚点（系统盘序列号）。

严格按亿方智云文档 ``docs/api-reference.md`` 的契约实现：

* ``machine_code``：只读 SMBIOS 三个槽位（UUID / 主板序列号 / BIOS 序列号），
  归一化后 ``sha256("yfyw-hwid-v2:<uuid>|<board>|<bios>")``；
* ``disk_code``：系统分区所在物理盘的序列号，``sha256("yfyw-disk-v1:<serial>")``。

设计约束（与文档一致）：

- **只读硬件，不写缓存文件**；每次运行重新采集，硬件不变则码不变；
- 不把机器 GUID、CPU ID、MAC、主机名、用户名、安装路径等易变/不跨系统的字段混进来；
- 某个槽位读不到就留空，三个槽位全空时**不返回 machine_code**（只发 device_key），
  绝不用其它字段顶替；
- 采集失败/被策略禁用时返回空字符串，由调用方决定是否省略字段；
- 结果做进程内缓存，避免每次 8 分钟上报都启动 PowerShell。
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from functools import lru_cache

_IS_WINDOWS = os.name == "nt"

#: 归一化后（去掉分隔符、全大写）应视为空的占位值
_GARBAGE = frozenset({
    "NONE",
    "NULL",
    "TOBEFILLEDBYOEM",
    "DEFAULTSTRING",
    "SYSTEMSERIALNUMBER",
    "NOTSPECIFIED",
    "INVALID",
    # 未烧写的 AMI 占位 UUID（两种字节序形态）
    "03000200040005000006000700080009",
    "00020003000405000006000700080009",
})

_MACHINE_PREFIX = "yfyw-hwid-v2:"
_DISK_PREFIX = "yfyw-disk-v1:"


def _clean(value: str | None) -> str:
    """按文档归一化：去分隔符、转大写；占位/全 0/全 F 当空。"""
    text = re.sub(r"[^0-9A-Z]", "", str(value or "").upper())
    if not text:
        return ""
    if re.fullmatch(r"0+", text) or re.fullmatch(r"F{8,}", text):
        return ""
    return "" if text in _GARBAGE else text


def _run_powershell(script: str, timeout: float = 10.0) -> list[str]:
    """执行只读 PowerShell 查询，返回非空输出行；失败返回空列表。"""
    if not _IS_WINDOWS:
        return []
    try:
        completed = subprocess.run(
            [
                os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if completed.returncode != 0:
            return []
        return [line.strip() for line in (completed.stdout or "").splitlines() if line.strip()]
    except Exception:  # noqa: BLE001 - 采集失败不阻塞启动/上报
        return []


def _smbios_parts() -> tuple[str, str, str]:
    """读取 Windows SMBIOS 三个槽位（原始值，未归一化）。"""
    script = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "$ErrorActionPreference='SilentlyContinue';"
        "$c=Get-CimInstance -ClassName Win32_ComputerSystemProduct;"
        "$b=Get-CimInstance -ClassName Win32_BaseBoard;"
        "$s=Get-CimInstance -ClassName Win32_BIOS;"
        "Write-Output $c.UUID; Write-Output $b.SerialNumber; Write-Output $s.SerialNumber;"
    )
    lines = _run_powershell(script)
    if len(lines) < 3:
        return ("", "", "")
    return (lines[0], lines[1], lines[2])


@lru_cache(maxsize=1)
def machine_code() -> str:
    """SMBIOS 机器码（64 位小写十六进制）；采集不到时返回空串。"""
    try:
        uuid, board, bios = _smbios_parts()
    except Exception:  # noqa: BLE001
        return ""
    parts = (_clean(uuid), _clean(board), _clean(bios))
    if not any(parts):
        return ""
    raw = _MACHINE_PREFIX + "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def disk_code() -> str:
    """系统盘物理序列号的磁盘锚点（64 位小写十六进制）；采集不到时返回空串。"""
    if not _IS_WINDOWS:
        return ""
    script = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "$ErrorActionPreference='SilentlyContinue';"
        "$drive=($env:SystemDrive -replace ':','');"
        "$p=Get-Partition -DriveLetter $drive -ErrorAction SilentlyContinue | "
        "Get-Disk -ErrorAction SilentlyContinue;"
        "Write-Output $p.SerialNumber;"
    )
    lines = _run_powershell(script)
    serial = _clean(lines[0] if lines else "")
    if not serial:
        return ""
    return hashlib.sha256((_DISK_PREFIX + serial).encode("utf-8")).hexdigest()


def clear_cache() -> None:
    """清空进程内缓存（测试/硬件热插拔排障用）。"""
    machine_code.cache_clear()
    disk_code.cache_clear()


def report_fields() -> dict:
    """返回可直接并入 client_ping 的字段；采集不到时省略对应键。"""
    fields: dict[str, str] = {}
    try:
        code = machine_code()
    except Exception:  # noqa: BLE001
        code = ""
    if code:
        fields["machine_code"] = code
    try:
        disk = disk_code()
    except Exception:  # noqa: BLE001
        disk = ""
    if disk:
        fields["disk_code"] = disk
    return fields
