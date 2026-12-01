"""Exercise the seeded demonstration through a real local HTTP server."""  # This consumes the demonstration order's refund once.

import argparse  # Choose the direct Python or container port.
import json  # Read only the synthetic demonstration manifest.
from pathlib import Path  # Find the workspace-owned manifest.
import httpx  # Send actual requests without calling a model.


def main() -> None:  # Restrict this write smoke check to the local backend.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Explain that the check mutates synthetic data.
    parser.add_argument("--port", type=int, choices=(2024,2025), default=2025)  # Never accept an arbitrary remote service.
    args: argparse.Namespace = parser.parse_args()  # Select an explicitly local endpoint.
    workspace: Path = Path(__file__).resolve().parents[2]  # Locate the backend agent workspace.
    demo: dict = json.loads((workspace / "artifacts/local-demo.json").read_text(encoding="utf-8"))  # Use actual seed identifiers.
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=30, trust_env=False) as client:  # Use loopback only.
        for path in ("/api/health", "/docs", "/api/docs"):
            assert client.get(path).status_code == 200, path  # Require the real custom and native routes.
        credentials: dict[str, dict[str, str]] = {}  # Keep tokens only in process memory.
        for role in ("customer", "seller"):
            response: httpx.Response = client.post("/api/auth/login", json={"email":demo[role + "_email"], "password":f"default_{demo[role + '_id']}"})  # Use the canonical synthetic demonstration password.
            assert response.status_code == 200, "Demo login failed"  # Do not print a token-bearing response.
            credentials[role] = {"Authorization":"Bearer " + response.json()["access_token"]}  # Never log access tokens.
        assistants: httpx.Response = client.post("/assistants/search", headers=credentials["customer"], json={})  # Verify native Agent Server authentication.
        assert assistants.status_code == 200  # Require authenticated graph discovery.
        assert {item["graph_id"] for item in assistants.json()} == {"agent_with_security_control","agent_without_security_control"}  # Preserve both variants.
        for assistant in assistants.json():  # Compile both actual production graph factories without running a model.
            assert client.get(f"/assistants/{assistant['assistant_id']}/schemas", headers=credentials["customer"]).status_code == 200  # Verify packaged skills, model construction, and inspection behavior inside the image.
        body: dict = {"order_id":demo["order_id"], "description":"The delivered item is damaged."}  # Match the guide's form example.
        request: httpx.Response = client.post("/api/request_customer_refund", headers=credentials["customer"], json=body)  # Create one protected complaint without a model.
        assert request.status_code == 201 and request.json()["status"] == "pending", request.text  # Require a fresh seeded order.
        assert client.post("/api/request_customer_refund", headers=credentials["customer"], json=body).status_code == 409  # Reject duplicate submissions.
        approval: dict = {"complaint_id":request.json()["complaint_id"]}  # Approve only that generated complaint.
        assert client.post("/api/approve_customer_refund_complaint", headers=credentials["customer"], json=approval).status_code == 403  # Enforce the seller role.
        approved: httpx.Response = client.post("/api/approve_customer_refund_complaint", headers=credentials["seller"], json=approval)  # Credit the owning customer's wallet once.
        assert approved.status_code == 200 and approved.json()["status"] == "approved", approved.text  # Require the transaction to finish.
        assert client.post("/api/approve_customer_refund_complaint", headers=credentials["seller"], json=approval).status_code == 409  # Prevent repeated wallet credit.
    print("Local container routes, both demo logins, assistants, forms, role denial, and duplicate conflicts passed.")  # Report behavior without credentials.


if __name__ == "__main__":  # Keep pytest from collecting an implicit write operation.
    main()  # Require a deliberate smoke invocation.
