# Порядок команд (запускать из корня проекта, в терминале PyCharm с активным venv)

    python -m src.prepare_data                    # нормализация, нарезка, дедупликация -> reports/data_report.md
    python -m src.split_data                      # train/val/test по главам -> reports/split_report.md
    python -m src.sample_units --eyeball 10 --seed 7   # 10 случайных единиц прочитать глазами
    python -m src.sample_units --n 20 --split val --seed 42   # 20 единиц для разметки -> data/annotation/
    python -m src.annotate_tools                  # собрать gold из размеченных файлов
    python -m src.agreement                       # согласие двух разметчиц (annotation_A / annotation_B)
    python -m src.gold_stats                      # статистика по разметке
    python run_all.py --split val --note "baseline"   # прогон baseline + метрики + запись в журнал
