"""Fine-tuning script for AvatarX YOLOv8 biomedical & municipal waste detector."""

import argparse
import os
import shutil
from pathlib import Path
from typing import List


DEFAULT_CLASSES: List[str] = [
    "blooded_cotton",
    "surgical_mask",
    "gauze",
    "iv_tube",
    "saline_bottle",
    "gloves",
    "syringe",
    "scalpel",
    "vial",
    "ampoule",
    "cardboard_box",
    "organic",
]


def scaffold_yolo_dataset(output_dir: Path) -> Path:
    """Create a starter YOLO dataset directory and data.yaml compatible with Ultralytics."""
    for split in ("train", "val"):
        (output_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (output_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    yaml_path = output_dir / "data.yaml"
    names_block = "\n".join(f"  {idx}: {name}" for idx, name in enumerate(DEFAULT_CLASSES))
    yaml_content = (
        f"path: {output_dir.resolve()}\n"
        "train: images/train\n"
        "val: images/val\n\n"
        "names:\n"
        f"{names_block}\n"
    )
    yaml_path.write_text(yaml_content, encoding="utf-8")
    print(f"[train.py] Scaffolded YOLO dataset config at: {yaml_path}")
    return yaml_path


def download_roboflow_dataset(workspace: str, project: str, version: int, dest: Path) -> Path:
    """Optionally download a YOLOv8-formatted dataset from Roboflow Universe."""
    api_key = os.getenv("ROBOFLOW_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ROBOFLOW_API_KEY environment variable is required to download from Roboflow."
        )

    try:
        from roboflow import Roboflow
    except ImportError as exc:
        raise RuntimeError(
            "Optional 'roboflow' package is not installed. Run: pip install roboflow"
        ) from exc

    rf = Roboflow(api_key=api_key)
    dataset = rf.workspace(workspace).project(project).version(version).download(
        "yolov8", location=str(dest)
    )
    return Path(dataset.location) / "data.yaml"


def train_model(
    data_yaml: Path,
    base_weights: str,
    epochs: int,
    imgsz: int,
    batch: int,
    device: str,
    export_weights: Path,
) -> None:
    """Fine-tune YOLOv8 and copy best weights to export path."""
    from ultralytics import YOLO

    model = YOLO(base_weights)
    results = model.train(
        data=str(data_yaml),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=device,
        project=str(Path(__file__).resolve().parent / "runs"),
        name="avatarx_waste",
        exist_ok=True,
    )

    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.exists():
        export_weights.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_pt, export_weights)
        print(f"[train.py] Exported best weights to: {export_weights}")
    else:
        print(f"[train.py] Training completed. Check save directory: {results.save_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fine-tune YOLOv8 for AvatarX waste sorting.")
    parser.add_argument("--data", type=Path, help="Path to YOLO data.yaml")
    parser.add_argument("--weights", default="yolov8n.pt", help="Base YOLO checkpoint")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="cpu", help="'cpu' or GPU index like '0'")
    parser.add_argument(
        "--export-to",
        type=Path,
        default=Path(__file__).resolve().parent / "weights" / "best.pt",
        help="Destination path for best trained checkpoint",
    )
    parser.add_argument(
        "--init-dataset-dir",
        type=Path,
        help="Create an empty starter YOLO dataset structure and exit",
    )
    parser.add_argument("--roboflow-workspace", type=str)
    parser.add_argument("--roboflow-project", type=str)
    parser.add_argument("--roboflow-version", type=int, default=1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.init_dataset_dir:
        scaffold_yolo_dataset(args.init_dataset_dir)
        return

    data_yaml = args.data
    if args.roboflow_workspace and args.roboflow_project:
        dest = Path(__file__).resolve().parent / "datasets" / args.roboflow_project
        data_yaml = download_roboflow_dataset(
            args.roboflow_workspace, args.roboflow_project, args.roboflow_version, dest
        )

    if not data_yaml or not data_yaml.exists():
        raise FileNotFoundError(
            "Provide --data path/to/data.yaml, --roboflow-workspace/--roboflow-project, "
            "or --init-dataset-dir to scaffold a new dataset."
        )

    train_model(
        data_yaml=data_yaml,
        base_weights=args.weights,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        export_weights=args.export_to,
    )


if __name__ == "__main__":
    main()
