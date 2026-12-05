from typing import List, Dict, Any, Optional
import numpy as np

def evaluate_detection_performance(
    ground_truth: List[int], # 1 = anomalous, 0 = normal
    predictions: List[int], # 1 = predicted anomaly, 0 = predicted normal
    anomaly_categories: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Evaluate anomaly detection performance against synthetic ground truth labels.
    Calculates Precision, Recall, F1 Score, False Positive Rate, Confusion Matrix,
    and granular breakdown across anomaly categories.
    """
    tp = sum(1 for yt, yp in zip(ground_truth, predictions) if yt == 1 and yp == 1)
    fp = sum(1 for yt, yp in zip(ground_truth, predictions) if yt == 0 and yp == 1)
    tn = sum(1 for yt, yp in zip(ground_truth, predictions) if yt == 0 and yp == 0)
    fn = sum(1 for yt, yp in zip(ground_truth, predictions) if yt == 1 and yp == 0)

    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = float(2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    accuracy = float((tp + tn) / len(ground_truth)) if ground_truth else 0.0

    category_breakdown = {}
    if anomaly_categories:
        cat_counts = {}
        cat_detected = {}
        for yt, yp, cat in zip(ground_truth, predictions, anomaly_categories):
            if yt == 1 and cat:
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
                if yp == 1:
                    cat_detected[cat] = cat_detected.get(cat, 0) + 1

        for cat, total in cat_counts.items():
            det = cat_detected.get(cat, 0)
            category_breakdown[cat] = {
                "total_planted": total,
                "detected": det,
                "detection_rate": round(float(det / total) if total > 0 else 0.0, 3)
            }

    return {
        "metrics": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "false_positive_rate": round(fpr, 4),
            "accuracy": round(accuracy, 4),
            "total_records_evaluated": len(ground_truth),
            "total_actual_anomalies": sum(ground_truth),
            "total_alerts_generated": sum(predictions)
        },
        "confusion_matrix": {
            "true_positives": tp,
            "false_positives": fp,
            "true_negatives": tn,
            "false_negatives": fn
        },
        "category_breakdown": category_breakdown
    }
