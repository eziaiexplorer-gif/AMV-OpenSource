"""Publish a completed project into a new or empty directory."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep


@contextmanager
def project_output(directory):
    if not isinstance(directory, (str, Path)) or not str(directory).strip():
        raise ValueError("Specify a new or empty output directory.")
    destination = Path(directory).resolve()
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError(f"Use a new or empty output directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = destination.with_name(f".{destination.name}.amv-build")
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ValueError(f"Another build has claimed {destination}. Choose a different output directory.") from error
    try:
        with TemporaryDirectory(prefix=".amv-stage-", dir=destination.parent) as temp:
            if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
                raise ValueError(f"Use a new or empty output directory: {destination}")
            staged = Path(temp) / "project"
            staged.mkdir()
            yield staged, destination
            removed_empty = False
            try:
                for attempt in range(6):
                    try:
                        if destination.is_dir():
                            destination.rmdir()
                            removed_empty = True
                        staged.rename(destination)
                    except PermissionError as error:
                        if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                            raise
                        sleep(.08 * 2**attempt)
                    else:
                        break
            except OSError:
                if removed_empty and not destination.exists():
                    destination.mkdir(exist_ok=True)
                raise
    finally:
        lock.rmdir()
