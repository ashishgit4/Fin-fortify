import csv
import io
import re
import math
from contextlib import closing
from datetime import datetime
from app.database.db_manager import get_db_connection, log_audit
from app.security import MAX_CSV_BYTES

class ETLIngestor:
    """
    Automated Financial ETL Ingestor with built-in validation, 
    duplicate detection, anomaly checking, and NIST governance audit logging.
    """
    
    @staticmethod
    def validate_date(date_str: str) -> bool:
        """Validates format YYYY-MM-DD."""
        if not date_str or not isinstance(date_str, str):
            return False
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date_str):
            return False
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return True
        except ValueError:
            return False

    @staticmethod
    def check_duplicate(cursor, date: str, tx_type: str, amount: float, category: str) -> bool:
        """Checks if a transaction with identical signature already exists in the DB."""
        cursor.execute(
            "SELECT COUNT(*) FROM transactions WHERE date = ? AND type = ? AND amount = ? AND category = ?",
            (date, tx_type, amount, category)
        )
        return cursor.fetchone()[0] > 0

    @classmethod
    def ingest_csv(cls, csv_content: str) -> dict:
        if len(csv_content.encode("utf-8")) > MAX_CSV_BYTES:
            raise ValueError("CSV exceeds size limit.")
        # Roll back the entire batch on unexpected failures; always close it.
        with closing(get_db_connection()) as conn, conn:
            return cls._ingest_csv(io.StringIO(csv_content), conn)

    @classmethod
    def ingest_csv_stream(cls, binary_stream) -> dict:
        """Process a bounded uploaded CSV without loading it all into memory."""
        with io.TextIOWrapper(binary_stream, encoding="utf-8-sig", newline="") as text_stream:
            with closing(get_db_connection()) as conn, conn:
                return cls._ingest_csv(text_stream, conn)

    @classmethod
    def _ingest_csv(cls, text_stream, conn) -> dict:
        """
        Parses, validates, and ingests financial records from a CSV string.
        CSV Columns: Date, Type, Amount, Category, Description
        """
        cursor = conn.cursor()
        
        records_processed = 0
        records_inserted = 0
        records_rejected = 0
        duplicates_found = 0
        anomalies_detected = 0
        
        log_audit("INFO", "ETL", "Started financial CSV ingestion pipeline.", conn=conn)
        
        # Parse CSV
        def bounded_lines():
            while True:
                line = text_stream.readline(65537)
                if not line:
                    break
                if len(line) > 65536:
                    raise ValueError("CSV line exceeds 64 KiB limit.")
                yield line
        reader = csv.DictReader(bounded_lines(), strict=True)
        
        # In case headers are lowercase or have spaces, normalize keys
        fieldnames = [field.strip().lower() for field in (reader.fieldnames or [])]
        if not {"date", "type", "amount", "category"}.issubset(fieldnames) or len(set(fieldnames)) != len(fieldnames):
            raise ValueError("Missing or duplicate CSV headers.")
        
        # Calculate historical average transaction size for anomaly detection (outliers)
        cursor.execute("SELECT AVG(amount) FROM transactions")
        avg_amount_row = cursor.fetchone()
        avg_historical_amount = avg_amount_row[0] if avg_amount_row and avg_amount_row[0] else 1000.0
        
        row_num = 1
        for row in reader:
            row_num += 1
            if None in row or any(value is None or len(value) > 2000 for value in row.values()):
                records_rejected += 1
                log_audit("WARNING", "ETL", "Malformed row.", conn=conn)
                continue
            # Normalize row keys
            normalized_row = {k.strip().lower(): v for k, v in row.items() if k}
            
            date = normalized_row.get("date", "").strip()
            tx_type = normalized_row.get("type", "").strip().lower()
            if tx_type == "revenue":
                tx_type = "income"
            amount_str = normalized_row.get("amount", "").strip()
            category = normalized_row.get("category", "").strip()
            description = normalized_row.get("description", "").strip()
            
            # 1. Basic format validations
            if not cls.validate_date(date):
                log_audit("WARNING", "ETL", f"Line {row_num} rejected: Invalid date format '{date}'. Expected YYYY-MM-DD.", conn=conn)
                records_rejected += 1
                continue
                
            if tx_type not in ["income", "expense"]:
                log_audit("WARNING", "ETL", f"Line {row_num} rejected: Invalid transaction type '{tx_type}'. Expected 'income' or 'expense'.", conn=conn)
                records_rejected += 1
                continue
                
            try:
                amount = float(amount_str)
                if not math.isfinite(amount) or amount < 0 or amount > 1_000_000_000_000:
                    raise ValueError("Negative value")
            except ValueError:
                log_audit("WARNING", "ETL", f"Line {row_num} rejected: Invalid amount '{amount_str}'. Must be a non-negative number.", conn=conn)
                records_rejected += 1
                continue
                
            # 2. Duplicate Detection (preventing double booking)
            if cls.check_duplicate(cursor, date, tx_type, amount, category):
                duplicates_found += 1
                log_audit("INFO", "ETL", f"Line {row_num} skipped: Duplicate transaction detected.", f"Date: {date}, Category: {category}, Amount: {amount}", conn=conn)
                continue
                
            # 3. Anomaly / Outlier Checking (NIST AI RMF Reliability & Safety)
            # Flag transaction if it is 10x larger than typical transactions
            if amount > (avg_historical_amount * 10):
                anomalies_detected += 1
                log_audit(
                    "WARNING", 
                    "ETL", 
                    f"Anomaly flagged at line {row_num}: Highly unusual transaction amount ₹{amount:.2f}.",
                    f"Value is {amount/avg_historical_amount:.1f}x higher than historical average of ₹{avg_historical_amount:.2f}. Category: {category}.",
                    conn=conn
                )
            
            # 4. Insert into database
            cursor.execute(
                "INSERT INTO transactions (date, type, amount, category, description) VALUES (?, ?, ?, ?, ?)",
                (date, tx_type, amount, category, description)
            )
            records_inserted += 1
            records_processed += 1
            
        
        result_summary = {
            "processed": records_processed,
            "inserted": records_inserted,
            "rejected": records_rejected,
            "duplicates": duplicates_found,
            "anomalies": anomalies_detected
        }
        
        log_audit(
            "INFO", 
            "ETL", 
            "CSV ingestion pipeline completed successfully.",
            f"Summary: Processed={records_processed}, Inserted={records_inserted}, Rejected={records_rejected}, Duplicates={duplicates_found}, Anomalies={anomalies_detected}",
            conn=conn
        )
        
        return result_summary
