import json, urllib.request

req = urllib.request.Request(
    'http://127.0.0.1:8000/api/check-ps4',
    data=json.dumps({"ps4_ip": "10.0.0.171"}).encode(),
    headers={'Content-Type': 'application/json'}
)

try:
    res = urllib.request.urlopen(req)
    print("STATUS:", res.status)
    print("BODY:", res.read().decode())
except Exception as e:
    print("ERROR:", e)
