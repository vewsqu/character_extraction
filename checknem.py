import json
from pathlib import Path

from src.agreement import compare
from src.annotate_tools import to_markup

root = Path(__file__).parent
old = root / "data" / "my_old"      # сюда сохраняем мою старую разметку, вне data/annotation
old.mkdir(exist_ok=True)


def restore_my_annotation(name):
    """Восстанавливаем мою разметку ex1/ex2 из data/texts + data/gold (если они ещё лежат)."""
    saved = old / f"{name}.txt"
    if saved.exists():              # уже восстановлено раньше — используем сохранённую копию
        return saved
    t, g = root / "data" / "texts" / f"{name}.txt", root / "data" / "gold" / f"{name}.json"
    if not (t.exists() and g.exists()):
        return None
    out = old / f"{name}.txt"
    out.write_text(to_markup(t.read_text(encoding="utf-8"), json.loads(g.read_text(encoding="utf-8"))),
                   encoding="utf-8", newline="\n")
    return out


ann = root / "data" / "annotation"
for mine, yours in [("ex1", "ex1  (1).txt"), ("ex2", "ex1  (2).txt")]:
    pa, pb = restore_my_annotation(mine), ann / yours
    if pa is None:
        print(f"{mine}: моей разметки в data/texts + data/gold уже нет, сравнивать не с чем\n")
    elif not pb.exists():
        print(f"{yours}: файла нет\n")
    else:
        print(f"=== моя {mine} vs ваша {yours} ===")
        compare(pa, pb)
        print()
