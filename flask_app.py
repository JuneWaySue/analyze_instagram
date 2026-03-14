# report_server.py
import os
import gzip
import json
from datetime import datetime
from flask import Flask, request, jsonify

app = Flask(__name__)
OUT_DIR = f'data/received_har/{datetime.now().date()}'
os.makedirs(OUT_DIR, exist_ok=True)

def try_decompress(body: bytes, encoding: str):
    if not encoding:
        return body
    enc = encoding.lower()
    if 'gzip' in enc:
        try:
            return gzip.decompress(body)
        except Exception as e:
            raise RuntimeError(f'gzip decompress error: {e}')
    return body

@app.route('/get_out_dir', methods=['GET'])
def get_out_dir():
    return os.path.abspath(OUT_DIR)

@app.route('/report', methods=['POST'])
def report():
    raw = request.get_data()
    content_encoding = request.headers.get('Content-Encoding', '') or ''

    # 解压（若有）
    try:
        body_bytes = try_decompress(raw, content_encoding)
    except Exception as e:
        return jsonify({'ok': False, 'error': f'decompress failed: {e}'}), 400

    # 解析 JSON
    try:
        payload = json.loads(body_bytes.decode('utf-8'))
    except Exception as e:
        return jsonify({'ok': False, 'error': f'json decode failed: {e}'}), 400

    # 验证为单个 HAR entry（必须包含 request 或 response）
    if not isinstance(payload, dict) or ('request' not in payload and 'response' not in payload):
        return jsonify({'ok': False, 'error': 'expected a single HAR entry with request or response field'}), 400

    # 将 entry 包装为标准 HAR log，便于后续导出或兼容工具
    har = {
        'log': {
            'version': '1.2',
            'creator': {'name': 'ProxyPin-report-server', 'version': '1.0'},
            'entries': [payload]
        }
    }

    # persist to file
    ts = datetime.now().strftime('%Y%m%dT%H%M%S%f')
    filename = os.path.join(OUT_DIR, f'har_{ts}.har')
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(har, f, ensure_ascii=False, indent=2)

    return jsonify({'ok': True, 'saved': filename}), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True, threaded=True)