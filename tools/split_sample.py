import csv
import os
import re
import sys
from pathlib import Path
from secrets import SystemRandom

HEADER = ["ola", "url", "commit", "licencia", "tecnologia"]


def split(rows):
    if len(rows) != 60 or any(len(row) != len(HEADER) for row in rows):
        raise ValueError("Se esperan 60 filas de cinco campos")
    for wave, url, sha, license_name, technology in rows:
        if wave not in {"1", "2", "3", "4", "6"} or not license_name or not technology:
            raise ValueError("Metadatos inválidos")
        if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", url):
            raise ValueError("URL inválida")
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Revisión inválida")
    if any(len({row[i].lower() for row in rows}) != 60 for i in (1, 2)):
        raise ValueError("Proyecto o revisión repetidos")
    shuffled = SystemRandom().sample(rows, len(rows))
    return sorted(shuffled[15:]), shuffled[:15]


def main():
    directory = Path(sys.argv[1])
    development, reserve = split(list(csv.reader(sys.stdin, delimiter="\t")))
    paths = [directory / name for name in ("reserva.tsv", "desarrollo.tsv")]
    if any(path.exists() for path in paths):
        raise FileExistsError("Ya existe una lista del sorteo")
    for path, rows in zip(paths, (reserve, development)):
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, delimiter="\t", lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)


if __name__ == "__main__":
    main()
