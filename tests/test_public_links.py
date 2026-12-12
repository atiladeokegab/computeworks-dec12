import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("public_ui", Path(__file__).resolve().parent.parent / "scripts" / "public_ui.py")
public_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_ui)

SIG = "2fTjaKwnVUbaXZBMtTWbmGvdzD1zn8haqGmUkMtQz4kaVAcNCLMVeCqnogH5UaSYmw45iDvhaq9prnsnJZzRu7im"
OWN = f"https://explorer.solana.com/tx/{SIG}?cluster=custom&customUrl=http%3A%2F%2F127.0.0.1%3A18899"
DEV = f"https://explorer.solana.com/tx/{SIG}?cluster=devnet"


def test_own_validator_links_go_to_box_tx_page_and_verify_url_is_complete():
    run = {"records": {"run_id": "R1", "signer": "K1", "verify_url": "/verify.html?record=/records/R1.jsonl"},
           "steps": [{"payment": {"url": OWN}}, {"payment": {"url": DEV}}], "trace": [f"paid ({OWN})"]}
    out = public_ui.public_links({"runs": [run], "providers": []})["runs"][0]
    assert out["steps"][0]["payment"]["url"] == f"/tx.html?sig={SIG}&run=R1"
    assert out["steps"][1]["payment"]["url"] == DEV
    assert out["trace"][0] == f"paid (/tx.html?sig={SIG}&run=R1)"
    assert out["records"]["verify_url"] == "/verify.html?record=/records/R1.jsonl&signer=K1&run=R1&rpc=%2Frpc"
    assert "127.0.0.1" not in str(out)
    old = public_ui.public_links({"runs": [{"records": {"run_id": "R2", "signer": "K1"}}]})["runs"][0]["records"]["verify_url"]
    assert old == "/verify.html?record=/records/R2.jsonl&signer=K1&run=R2&rpc=%2Frpc"
    assert public_ui.public_links(public_ui.public_links({"runs": [run]})) == public_ui.public_links({"runs": [run]})
