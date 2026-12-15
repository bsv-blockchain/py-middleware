"""
Payment acceptance compatibility with the TS AuthFetch client.

AuthFetch answers a 402 with the header
``x-bsv-payment: {"derivationPrefix", "derivationSuffix", "transaction"}``
where ``transaction`` is base64 of the AtomicBEEF (BRC-95) returned by
``wallet.createAction``. The server must echo a wallet nonce as the derivation
prefix, verify it, check output 0 covers the price, and pass the AtomicBEEF
bytes to ``wallet.internalize_action`` (payment-express-middleware/src/index.ts).
"""

import base64
import json
import os

import pytest
from bsv.auth.utils import verify_nonce
from bsv.keys import PrivateKey
from bsv.wallet import ProtoWallet
from django.http import JsonResponse
from django.test import RequestFactory

from bsv_middleware.py_sdk_bridge import PySdkBridge
from bsv_middleware.types import AuthInfo, BSVPayment
from examples.django_example.adapter.payment_middleware_complete import (
    BSVPaymentMiddleware,
)

# AtomicBEEF generated with @bsv/sdk 2.1.6 (TS), copied from py-sdk
# tests/bsv/beef/ts_sdk_vectors.json ("atomic_B"): subject tx pays 900 sat at output 0.
TS_ATOMIC_BEEF = bytes.fromhex(
    "01010101046b285658fdda5c25dd0cdc34800bbc248559a5248f4716aaa9eb41e171482e0200beef"
    "01fe00350c0002020202ad00d812c7845787b668d3e89cb09bc008c2cf9040e689186c6960aa57ff"
    "5c1e0300333333333333333333333333333333333333333333333333333333333333333301000044"
    "44444444444444444444444444444444444444444444444444444444444444020100010000000199"
    "99999999999999999999999999999999999999999999999999999999999999000000000100ffffff"
    "ff02e8030000000000000151d007000000000000015100000000000100000001ad00d812c7845787"
    "b668d3e89cb09bc008c2cf9040e689186c6960aa57ff5c1e000000000100ffffffff018403000000"
    "000000015100000000"
)
TS_TXID = "2e4871e141eba9aa16478f24a5598524bc0b8034dc0cdd255cdafd5856286b04"
TS_SATOSHIS = 900
CLIENT_KEY = PrivateKey().public_key().hex()


class PaymentWallet(ProtoWallet):
    """ProtoWallet for nonce HMACs plus a recording BRC-100 internalize_action."""

    def __init__(self, result=None):
        super().__init__(PrivateKey())
        self.calls = []
        self.result = result or {"accepted": True, "isMerge": False}

    def internalize_action(self, args, originator=None):
        self.calls.append((args, originator))
        return self.result


def _middleware(wallet, price=TS_SATOSHIS):
    return BSVPaymentMiddleware(
        lambda request: JsonResponse({"ok": True}),
        calculate_request_price=lambda request: price,
        wallet=wallet,
    )


def _request(payment=None):
    headers = {} if payment is None else {"HTTP_X_BSV_PAYMENT": json.dumps(payment)}
    request = RequestFactory().get("/paid/", **headers)
    request.auth = AuthInfo(identity_key=CLIENT_KEY)
    return request


def _ts_payment(prefix, transaction=TS_ATOMIC_BEEF):
    return {
        "derivationPrefix": prefix,
        "derivationSuffix": base64.b64encode(os.urandom(48)).decode(),
        "transaction": base64.b64encode(transaction).decode(),
    }


def _challenge_prefix(middleware):
    response = middleware(_request())
    assert response.status_code == 402
    return response["x-bsv-payment-derivation-prefix"]


def test_challenge_derivation_prefix_is_wallet_nonce():
    wallet = PaymentWallet()
    prefix = _challenge_prefix(_middleware(wallet))
    assert len(base64.b64decode(prefix, validate=True)) == 48
    assert verify_nonce(prefix, wallet)


def test_accepts_ts_atomic_beef_payment():
    wallet = PaymentWallet()
    middleware = _middleware(wallet)
    payment = _ts_payment(_challenge_prefix(middleware))
    request = _request(payment)

    response = middleware(request)

    assert response.status_code == 200, response.content
    assert response["x-bsv-payment-satoshis-paid"] == str(TS_SATOSHIS)
    args, _ = wallet.calls[0]
    assert args == {
        "tx": TS_ATOMIC_BEEF,
        "outputs": [
            {
                "paymentRemittance": {
                    "derivationPrefix": payment["derivationPrefix"],
                    "derivationSuffix": payment["derivationSuffix"],
                    "senderIdentityKey": CLIENT_KEY,
                },
                "outputIndex": 0,
                "protocol": "wallet payment",
            }
        ],
        "description": "Payment for request",
    }
    assert request.payment.satoshis_paid == TS_SATOSHIS
    assert request.payment.transaction_id == TS_TXID


@pytest.mark.parametrize(
    "price, transaction, code",
    [
        (TS_SATOSHIS + 1, TS_ATOMIC_BEEF, "ERR_INVALID_PAYMENT"),  # underpaid
        (TS_SATOSHIS, TS_ATOMIC_BEEF[36:], "ERR_INVALID_PAYMENT"),  # plain BEEF, not atomic
    ],
)
def test_rejects_invalid_payment_before_wallet(price, transaction, code):
    wallet = PaymentWallet()
    middleware = _middleware(wallet, price)
    response = middleware(_request(_ts_payment(_challenge_prefix(middleware), transaction)))
    assert response.status_code == 400
    assert json.loads(response.content)["code"] == code
    assert wallet.calls == []


def test_rejects_prefix_not_issued_by_wallet():
    wallet = PaymentWallet()
    forged = base64.b64encode(os.urandom(48)).decode()
    response = _middleware(wallet)(_request(_ts_payment(forged)))
    assert json.loads(response.content)["code"] == "ERR_INVALID_DERIVATION_PREFIX"
    assert wallet.calls == []


def test_rejects_payment_not_newly_accepted():
    wallet = PaymentWallet(result={"accepted": True, "isMerge": True})
    middleware = _middleware(wallet)
    response = middleware(_request(_ts_payment(_challenge_prefix(middleware))))
    assert response.status_code == 402
    assert json.loads(response.content)["code"] == "ERR_PAYMENT_REJECTED"


def test_bridge_internalize_decodes_base64_atomic_beef():
    wallet = PaymentWallet()
    payment = BSVPayment(
        derivation_prefix="cHJlZml4",
        derivation_suffix="c3VmZml4",
        transaction=base64.b64encode(TS_ATOMIC_BEEF).decode(),
        sender_identity_key=CLIENT_KEY,
    )

    result = PySdkBridge(wallet).internalize_action(payment)

    assert result == {"accepted": True, "satoshisPaid": TS_SATOSHIS, "transactionId": TS_TXID}
    args, originator = wallet.calls[0]
    assert args["tx"] == TS_ATOMIC_BEEF
    assert args["outputs"][0]["paymentRemittance"]["senderIdentityKey"] == CLIENT_KEY
    assert originator == "payment_middleware"
