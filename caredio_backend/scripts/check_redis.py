import pickle
import redis

r = redis.Redis(host='localhost', port=6379, db=2, decode_responses=False)
keys = r.keys('buffers:*')
print('keys:', keys)
for k in keys:
    llen = r.llen(k)
    print(f'\n{k.decode()} -> llen: {llen}')
    items = r.lrange(k, 0, -1)
    for i, raw in enumerate(items):
        item = pickle.loads(raw)
        print(f'  [{i}] signal_id={item["signal_id"]} seq_no={item["seq_no"]} start_at={item["start_at"]} data_bytes={len(item["data"])}')
