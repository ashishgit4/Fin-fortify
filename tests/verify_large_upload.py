"""Manual real-HTTP 50 MiB synthetic upload; uses a disposable local database."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import httpx


def main():
    with tempfile.TemporaryDirectory(prefix='finfortify-upload-') as directory:
        root = Path(directory)
        ledger = root / 'synthetic.csv'
        rows = 0
        with ledger.open('wb') as f:
            f.write(b'Date,Type,Amount,Category,Description\n')
            while f.tell() < 50 * 1024 * 1024:
                f.write(f'2026-01-01,income,10,Synthetic{rows},'.encode() + b'Synthetic test only ' + b'x' * 1850 + b'\n')
                rows += 1
        env = {**os.environ, 'AFIS_DATABASE_PATH': str(root / 'test.db'), 'AFIS_PUBLIC_DEMO': 'false'}
        with (root / 'server.log').open('w') as log:
            server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8779'], env=env, stdout=log, stderr=log)
            try:
                with httpx.Client(base_url='http://127.0.0.1:8779', timeout=180, trust_env=False) as client:
                    for _ in range(100):
                        try:
                            if client.get('/api/system/health').status_code == 200:
                                break
                        except httpx.ConnectError:
                            pass
                        time.sleep(.1)
                    before = client.get('/api/kpis').json()['current_cash']
                    start = time.monotonic()
                    with ledger.open('rb') as f:
                        response = client.post('/api/ingest', files={'file': ('synthetic.csv', f, 'text/csv')})
                    assert response.status_code == 200, response.text
                    assert response.json()['summary']['inserted'] == rows, response.text
                    after = client.get('/api/kpis').json()['current_cash']
                    assert abs(after - before - rows * 10) < .01
                    for endpoint in ['transactions', 'forecast', 'nist-audit', 'system/health']:
                        assert client.get('/api/' + endpoint).status_code == 200
                    for endpoint, payload in [('protection/crisis', dict(revenue_drop_percent=30, expense_increase_percent=10, recovery_months=6)), ('protection/insurance-gap', {}), ('forecast/whatif', {}), ('chat', {'message': 'Show cash runway'})]:
                        result = client.post('/api/' + endpoint, json=payload)
                        assert result.status_code == 200, result.text
                    print(dict(bytes=ledger.stat().st_size, rows=rows, seconds=round(time.monotonic()-start, 2), cash_delta=round(after-before,2), endpoints='passed'))
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()
