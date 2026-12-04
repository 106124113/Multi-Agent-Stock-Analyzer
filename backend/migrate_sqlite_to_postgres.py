"""One-time migration script to copy the NSE/BSE stock catalog from local SQLite (stocks.db) to Supabase PostgreSQL."""

import os
import sqlite3
from dotenv import load_dotenv

dotenv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(dotenv_path, override=True)

import database


def migrate():
    if not database.is_postgres():
        print("ERROR: DATABASE_URL is not set to a PostgreSQL URL in backend/.env.")
        return

    sqlite_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stocks.db")
    if not os.path.exists(sqlite_path):
        print(f"ERROR: SQLite file not found at {sqlite_path}")
        return

    print("[1/3] Initializing PostgreSQL tables on Supabase...")
    database.init_db()

    print("[2/3] Reading stocks from local stocks.db...")
    s_conn = sqlite3.connect(sqlite_path)
    s_conn.row_factory = sqlite3.Row
    rows = s_conn.execute(
        """
        SELECT symbol, company_name, exchange, scrip_code, sector, industry, isin, series,
               market_cap_category, currency, description, headquarters, listing_date,
               is_active, is_prototype_data, data_source, imported_at
        FROM stocks
        """
    ).fetchall()
    s_conn.close()
    print(f"      Found {len(rows)} stock listings.")

    print("[3/3] Batch upserting into Supabase PostgreSQL...")
    pg_conn = database.get_db_connection()
    cur = pg_conn.cursor()
    batch_sql = """
    INSERT INTO stocks (
        symbol, company_name, exchange, scrip_code, sector, industry, isin, series,
        market_cap_category, currency, description, headquarters, listing_date,
        is_active, is_prototype_data, data_source, imported_at
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (symbol, exchange) DO UPDATE SET
        company_name = EXCLUDED.company_name,
        scrip_code = COALESCE(EXCLUDED.scrip_code, stocks.scrip_code),
        sector = COALESCE(EXCLUDED.sector, stocks.sector),
        industry = COALESCE(EXCLUDED.industry, stocks.industry),
        isin = COALESCE(EXCLUDED.isin, stocks.isin),
        series = COALESCE(EXCLUDED.series, stocks.series),
        is_active = EXCLUDED.is_active,
        is_prototype_data = EXCLUDED.is_prototype_data,
        data_source = EXCLUDED.data_source,
        imported_at = EXCLUDED.imported_at
    """
    params_list = [
        (
            r["symbol"], r["company_name"], r["exchange"], r["scrip_code"],
            r["sector"], r["industry"], r["isin"], r["series"],
            r["market_cap_category"], r["currency"], r["description"],
            r["headquarters"], r["listing_date"], r["is_active"],
            r["is_prototype_data"], r["data_source"], r["imported_at"]
        )
        for r in rows
    ]

    chunk_size = 500
    for i in range(0, len(params_list), chunk_size):
        chunk = params_list[i:i + chunk_size]
        cur._cur.executemany(batch_sql, chunk)
        pg_conn.commit()
        print(f"      Migrated {min(i + chunk_size, len(params_list))}/{len(params_list)}...")

    pg_conn.commit()
    pg_conn.close()
    print(f"Done! Successfully migrated {len(rows)} listings to Supabase PostgreSQL.")


if __name__ == "__main__":
    migrate()
