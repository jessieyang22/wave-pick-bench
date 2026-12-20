"""Download UCI Online Retail II (CC BY 4.0), verify sha256, and write a clean order-line parquet.

Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii
Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
"""
import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
DATA = Path(__file__).parent / "data"
ZIP = DATA / "online_retail_ii.zip"
OUT = DATA / "lines.parquet"


def download():
    DATA.mkdir(exist_ok=True)
    if not ZIP.exists():
        req = urllib.request.Request(URL, headers={"User-Agent": "wave-pick-bench/0.1"})
        with urllib.request.urlopen(req) as r:
            ZIP.write_bytes(r.read())
    digest = hashlib.sha256(ZIP.read_bytes()).hexdigest()
    if digest != SHA256:
        sys.exit(f"sha256 mismatch: {digest}")


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    stats = {"raw_rows": int(len(raw))}
    df = raw.rename(columns={"Customer ID": "CustomerID"})
    df["Invoice"] = df["Invoice"].astype(str)
    df["StockCode"] = df["StockCode"].astype(str).str.strip().str.upper()
    df = df[~df["Invoice"].str.startswith("C")]  # cancellations
    df = df[df["Quantity"] > 0]
    # product SKUs start with 5 digits; drops POST, DOT, M, BANK CHARGES, gift vouchers, etc.
    df = df[df["StockCode"].str.match(r"^\d{5}")]
    df = df.drop_duplicates(subset=["Invoice", "StockCode"])
    df = df[["Invoice", "StockCode", "InvoiceDate"]].copy()
    # one timestamp per invoice (first line's)
    df["InvoiceDate"] = df.groupby("Invoice")["InvoiceDate"].transform("min")
    stats["clean_lines"] = int(len(df))
    stats["orders"] = int(df["Invoice"].nunique())
    stats["skus"] = int(df["StockCode"].nunique())
    return df.reset_index(drop=True), stats


def main():
    download()
    with zipfile.ZipFile(ZIP) as z:
        name = [n for n in z.namelist() if n.endswith(".xlsx")][0]
        xb = io.BytesIO(z.read(name))
    sheets = pd.read_excel(xb, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    raw = pd.concat(sheets.values(), ignore_index=True)
    raw = raw.drop_duplicates()  # the two sheets overlap in Dec 2010
    df, stats = clean(raw)
    df.to_parquet(OUT, index=False)
    print(stats)


if __name__ == "__main__":
    main()
