import json
import os
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

BASE_URL = os.environ.get("BASE_URL", "http://localhost")
TOKEN_URL = f"{BASE_URL}/auth/realms/bidhub/protocol/openid-connect/token"
BIDDERS = ["licitator1", "licitator2", "licitator3"]
THREADS = 12


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, json.loads(res.read() or "null"), res.headers.get("X-Replica")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or "null"), err.headers.get("X-Replica")


def login(username):
    form = urllib.parse.urlencode(
        {"grant_type": "password", "client_id": "bidhub-web", "username": username, "password": "parola123"}
    ).encode()
    with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=form)) as res:
        return json.loads(res.read())["access_token"]


def new_open_lot(seller_token):
    closes_at = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    status, lot, _ = call("POST", "/api/v1/lots", seller_token, {
        "title": "Lot pentru test de concurenta",
        "category": "test",
        "start_price": 500,
        "min_increment": 50,
        "closes_at": closes_at,
    })
    assert status == 201, (status, lot)
    status, lot, _ = call("PATCH", f"/api/v1/lots/{lot['id']}", seller_token, {"status": "OPEN"})
    assert status == 200, (status, lot)
    return lot["id"]


def fire(lot_id, tokens, amounts):
    barrier = threading.Barrier(len(amounts))
    results = [None] * len(amounts)

    def worker(i):
        barrier.wait()
        results[i] = call("POST", f"/api/v1/lots/{lot_id}/bids", tokens[i % len(tokens)], {"amount": amounts[i]})

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(len(amounts))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def check(name, ok, detail=""):
    print(f"  [{'OK' if ok else 'ESEC'}] {name} {detail}")
    return ok


def scenario_same_amount(seller, tokens):
    print(f"\nScenariul 1: {THREADS} oferte de 550 trimise in acelasi timp pe un lot de 500 (pas 50)")
    lot_id = new_open_lot(seller)
    results = fire(lot_id, tokens, [550] * THREADS)
    codes = Counter(r[0] for r in results)
    replicas = Counter(r[2] for r in results)
    print(f"  coduri: {dict(codes)}  replici: {dict(replicas)}")
    _, lot, _ = call("GET", f"/api/v1/lots/{lot_id}")
    _, bids, _ = call("GET", f"/api/v1/lots/{lot_id}/bids")
    return all([
        check("exact un raspuns 201", codes[201] == 1),
        check("restul primesc 409", codes[409] == THREADS - 1),
        check("pretul curent este 550", lot["current_price"] == 550, f"(este {lot['current_price']})"),
        check("o singura oferta salvata", bids["total"] == 1, f"(sunt {bids['total']})"),
        check("cererile au ajuns pe mai multe replici", len(replicas) > 1),
    ])


def scenario_different_amounts(seller, tokens):
    amounts = [550 + 50 * i for i in range(THREADS)]
    print(f"\nScenariul 2: {THREADS} oferte diferite ({amounts[0]}..{amounts[-1]}) trimise in acelasi timp")
    lot_id = new_open_lot(seller)
    results = fire(lot_id, tokens, amounts)
    accepted = sorted(amounts[i] for i, r in enumerate(results) if r[0] == 201)
    codes = Counter(r[0] for r in results)
    print(f"  coduri: {dict(codes)}  acceptate: {accepted}")
    _, lot, _ = call("GET", f"/api/v1/lots/{lot_id}")
    _, bids, _ = call("GET", f"/api/v1/lots/{lot_id}/bids?size=100")
    saved = sorted(b["amount"] for b in bids["items"])
    return all([
        check("doar coduri 201 si 409", set(codes) <= {201, 409}),
        check("fiecare 201 are oferta salvata", saved == accepted),
        check("pretul curent este cea mai mare oferta acceptata", lot["current_price"] == accepted[-1],
              f"({lot['current_price']})"),
        check("oferta maxima trimisa a fost acceptata", accepted[-1] == amounts[-1]),
    ])


def main():
    seller = login("vanzator1")
    tokens = [login(u) for u in BIDDERS]
    ok = scenario_same_amount(seller, tokens) & scenario_different_amounts(seller, tokens)
    print("\nREZULTAT:", "toate verificarile au trecut" if ok else "exista verificari esuate")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
