import numpy as np


def explain(model, X) -> dict:
    try:
        import shap
    except ImportError:
        return {"status": "unavailable", "message": "shap dependency is not installed"}
    try:
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X)
        if isinstance(vals, list):
            serializable = [np.asarray(v).tolist() for v in vals]
        else:
            serializable = np.asarray(vals).tolist()
        base = np.asarray(explainer.expected_value).tolist()
        return {"status": "Success", "backend": "SHAP", "values": serializable, "base_values": base}
    except Exception as exc:
        return {"status": "unavailable", "message": str(exc)}
