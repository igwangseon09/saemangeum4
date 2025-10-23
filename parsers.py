import pandas as pd

def parse_pdf_with_tabula(pdf_path):
    try:
        import tabula
    except Exception as e:
        raise RuntimeError("tabula-py 미설치") from e
    try:
        dfs = tabula.read_pdf(pdf_path, pages="all", lattice=True)
    except Exception as e:
        raise RuntimeError("tabula-py 실행 실패(Java 필요)") from e
    if not dfs:
        return pd.DataFrame()
    df = max(dfs, key=lambda d: d.shape[0]*d.shape[1]).copy()
    df.columns = [str(c).strip() for c in df.columns]
    colmap = {"공구":"공구", "구역":"공구", "연도":"입주연도", "입주연도":"입주연도", "업체명":"업체명", "기업명":"업체명"}
    for src, dst in list(colmap.items()):
        if src in df.columns and dst not in df.columns:
            df = df.rename(columns={src: dst})
    keep = [c for c in ["공구","입주연도","업체명"] if c in df.columns]
    if not keep:
        return pd.DataFrame()
    return df[keep]

def parse_excel(path):
    try:
        return pd.read_excel(path)
    except Exception:
        return pd.DataFrame()

def normalize(df):
    import numpy as np
    if df.empty: return df
    for c in ["공구","입주연도","업체명"]:
        if c not in df.columns:
            return pd.DataFrame()
    df = df.dropna(how="all").copy()
    df["공구"] = (df["공구"].astype(str).str.replace(r"[^0-9]", "", regex=True))
    df = df[df["공구"].str.len()>0].copy()
    df["공구"] = df["공구"].astype(int).astype(str) + "공구"
    df["입주연도"] = pd.to_numeric(df["입주연도"], errors="coerce").astype("Int64")
    df["업체명"] = df["업체명"].astype(str).str.strip()
    return df[["공구","입주연도","업체명"]]
