"""配置和当日账本的原子保存、校验及恢复。"""
from datetime import datetime
import json


def _replace(path, raw):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)


def save_state(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    _replace(path, raw)
    _replace(path.with_suffix(".bak"), raw)


def load_state(path, validate):
    backup = path.with_suffix(".bak")
    damaged = None
    for source in (path, backup):
        try:
            raw = source.read_bytes()
        except FileNotFoundError:
            continue
        try:
            value = json.loads(raw.decode("utf-8-sig"))
            if not isinstance(value, dict) or not validate(value):
                raise ValueError
        except (ValueError, TypeError, OverflowError):
            if source == path:
                damaged = raw
            continue
        if source == backup:
            if damaged is not None:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                path.with_suffix(f".{stamp}.damaged").write_bytes(damaged)
            _replace(path, raw)
        elif not backup.exists() or backup.read_bytes() != raw:
            _replace(backup, raw)
        return value
    if damaged is not None or backup.exists():
        raise ValueError(f"{path.name} 无法恢复，原件已保留。请家长从备份恢复后重启。")
    return None
