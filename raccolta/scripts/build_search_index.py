"""Indice locale dei nomi: conserva intatte tutte le informazioni del catalogo."""
import json
import re
import unicodedata
from pathlib import Path

def normalize(value):
    value = unicodedata.normalize('NFD', str(value or ''))
    value = re.sub('[\u0300-\u036f]', '', value).lower()
    return re.sub('[^a-z0-9]+', ' ', value).strip()

def indexed_catalog(data, store_directory=None):
    words = {}
    products = data['products']
    for i, product in enumerate(products):
        groups = [normalize(product['name']), normalize(product['store'] + ' ' + product['category'])]
        for field, value in enumerate(groups):
            for word in set(value.split()):
                words.setdefault(word, [[], []])[field].append(i)
    return {**data, 'storeDirectory': {'stores': []}, 'searchIndex': {'version': 1, 'ids': [p['id'] for p in products], 'labels': ['\x1f'.join([p['name'],p['store'],p['category']]) for p in products], 'words': words}}

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    stores = json.loads((root / 'dist/stores.json').read_text(encoding='utf-8')) if (root / 'dist/stores.json').exists() else {'stores': []}
    data = indexed_catalog(json.loads((root / 'dist/catalog.json').read_text(encoding='utf-8')), stores)
    content = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    (root / 'dist/catalog.json').write_text(content, encoding='utf-8')
    (root / 'dist/offerte-locali.json').write_text(content, encoding='utf-8')
    print('Offerte locali indicizzate:', len(data['products']), 'articoli;', len(data['searchIndex']['words']), 'parole')
