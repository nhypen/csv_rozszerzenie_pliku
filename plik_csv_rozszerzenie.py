
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Reader/Writer tablic 2D (list of lists) z obsługą CSV/JSON/TXT/PICKLE.
Uruchomienie:
    python reader.py <wejście> <wyjście> <x,y,wartość> ...
Przykład:
    python reader.py in.json out.csv 0,0,gitara 3,1,kubek 1,2,17 3,3,0
"""

import argparse
import csv
import json
import os
import pickle
import sys
from abc import ABC, abstractmethod
from typing import List, Any, Optional


# ---------- Narzędzia pomocnicze ----------

def smart_parse_value(s: str) -> Any:
    """
    Spróbuj zamienić string na typ liczbowy/bool/None, w przeciwnym razie zwróć string.
    """
    ss = s.strip()

    low = ss.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None

    # int
    try:
        if ss.startswith(("0", "-0")) and ss != "0":
            raise ValueError
        return int(ss)
    except ValueError:
        pass

    # float
    try:
        return float(ss.replace(",", "."))
    except ValueError:
        pass

    return ss


def ensure_size(table: List[List[Any]], row: int, col: int) -> None:
    """
    Zapewnij, że tabela ma co najmniej (row+1) wierszy i (col+1) kolumn w danym wierszu.
    Brakujące elementy wypełniamy pustym stringiem.
    """
    while len(table) <= row:
        table.append([])

    while len(table[row]) <= col:
        table[row].append("")


def print_table(table: List[List[Any]]) -> None:
    """
    Wypisz tablicę w formacie CSV (prosto i czytelnie do terminala).
    """
    for r in table:
        out_cells = []
        for v in r:
            s = "" if v is None else str(v)
            if "," in s or '"' in s:
                s = '"' + s.replace('"', '""') + '"'
            out_cells.append(s)
        print(",".join(out_cells))


def infer_format_from_extension(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        return "csv"
    if ext == ".json":
        return "json"
    if ext == ".txt":
        return "txt"
    if ext in (".pickle", ".pkl"):
        return "pickle"
    raise ValueError(f"Nieznane rozszerzenie pliku: {ext}")


# ---------- Warstwa modeli danych ----------

class DataTable:
    """Prosta tablica 2D z modyfikacjami x,y,value (x=kolumna, y=wiersz)."""

    def __init__(self, rows: Optional[List[List[Any]]] = None) -> None:
        self.rows: List[List[Any]] = rows if rows is not None else []

    def apply_change(self, x: int, y: int, value: Any) -> None:
        ensure_size(self.rows, y, x)
        self.rows[y][x] = value

    def apply_changes_from_strings(self, changes: List[str]) -> None:
        for ch in changes:
            try:
                x_str, y_str, val_str = ch.split(",", 2)
            except ValueError:
                raise ValueError(
                    f"Niepoprawna zmiana '{ch}'. Oczekiwany format: x,y,wartosc"
                )
            try:
                x = int(x_str)
                y = int(y_str)
                if x < 0 or y < 0:
                    raise ValueError
            except ValueError:
                raise ValueError(
                    f"Niepoprawna pozycja w zmianie '{ch}'. x i y muszą być nieujemnymi liczbami całkowitymi."
                )
            value = smart_parse_value(val_str)
            self.apply_change(x, y, value)


# ---------- Warstwa I/O z wykorzystaniem klas i dziedziczenia ----------

class BaseLoader(ABC):
    @abstractmethod
    def load(self, path: str) -> DataTable:
        ...


class BaseSaver(ABC):
    @abstractmethod
    def save(self, table: DataTable, path: str) -> None:
        ...


# --- CSV ---

class CSVLoader(BaseLoader):
    def load(self, path: str) -> DataTable:
        rows: List[List[Any]] = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            for r in reader:
                rows.append([smart_parse_value(cell) for cell in r])
        return DataTable(rows)


class CSVSaver(BaseSaver):
    def save(self, table: DataTable, path: str) -> None:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            for r in table.rows:
                writer.writerow(["" if v is None else v for v in r])


# --- JSON (lista list) ---

class JSONLoader(BaseLoader):
    def load(self, path: str) -> DataTable:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Plik JSON musi zawierać listę wierszy (listę list).")
        rows: List[List[Any]] = []
        for row in data:
            if isinstance(row, list):
                rows.append(row)
            else:
                raise ValueError("Każdy element JSON musi być listą (wierszem).")
        return DataTable(rows)


class JSONSaver(BaseSaver):
    def save(self, table: DataTable, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(table.rows, f, ensure_ascii=False)


# --- TXT (linia = CSV bez cudzysłowów) ---

class TXTLoader(BaseLoader):
    def load(self, path: str) -> DataTable:
        rows: List[List[Any]] = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line == "":
                    rows.append([])
                else:
                    cells = [smart_parse_value(c) for c in line.split(",")]
                    rows.append(cells)
        return DataTable(rows)


class TXTSaver(BaseSaver):
    def save(self, table: DataTable, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            for r in table.rows:
                cells = ["" if v is None else str(v) for v in r]
                f.write(",".join(cells) + "\n")


# --- PICKLE (pickle listy list) ---

class PickleLoader(BaseLoader):
    def load(self, path: str) -> DataTable:
        with open(path, "rb") as f:
            data = pickle.load(f)
        if not isinstance(data, list):
            raise ValueError("Pickle musi zawierać listę wierszy (listę list).")
        for row in data:
            if not isinstance(row, list):
                raise ValueError("Każdy wiersz w pickle musi być listą.")
        return DataTable(data)


class PickleSaver(BaseSaver):
    def save(self, table: DataTable, path: str) -> None:
        with open(path, "wb") as f:
            pickle.dump(table.rows, f)


# ---------- Fabryki ----------

def get_loader_for(path: str) -> BaseLoader:
    fmt = infer_format_from_extension(path)
    if fmt == "csv":
        return CSVLoader()
    if fmt == "json":
        return JSONLoader()
    if fmt == "txt":
        return TXTLoader()
    if fmt == "pickle":
        return PickleLoader()
    raise RuntimeError("Brak loadera dla formatu: " + fmt)


def get_saver_for(path: str) -> BaseSaver:
    fmt = infer_format_from_extension(path)
    if fmt == "csv":
        return CSVSaver()
    if fmt == "json":
        return JSONSaver()
    if fmt == "txt":
        return TXTSaver()
    if fmt == "pickle":
        return PickleSaver()
    raise RuntimeError("Brak savera dla formatu: " + fmt)


# ---------- CLI ----------

def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Czytaj/modyfikuj/zapisuj tablice 2D (CSV/JSON/TXT/PICKLE)."
    )
    p.add_argument("input", help="Plik wejściowy: .csv | .json | .txt | .pickle/.pkl")
    p.add_argument("output", help="Plik wyjściowy: .csv | .json | .txt | .pickle/.pkl")
    p.add_argument(
        "changes",
        nargs="*",
        help='Zmiany w formacie "x,y,wartosc" (x=kolumna, y=wiersz, liczone od 0)',
    )
    return p.parse_args(argv)


def main(argv: List[str]) -> int:
    try:
        args = parse_args(argv)

        loader = get_loader_for(args.input)
        saver = get_saver_for(args.output)

        table = loader.load(args.input)
        table.apply_changes_from_strings(args.changes)

        # 1) Wyświetl w terminalu
        print_table(table.rows)

        # 2) Zapisz do pliku
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        saver.save(table, args.output)

        return 0
    except Exception as e:
        sys.stderr.write(f"❌ Błąd: {e}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))


