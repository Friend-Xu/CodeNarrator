from src.models.common import SourceBundle
from src.collector.github import clone_and_extract


class SourceCollector:
    """Entry point for collecting source files from various input types."""

    SUPPORTED_TYPES = {"github_repo"}

    def collect(self, source_type: str, url: str, **kwargs) -> SourceBundle:
        if source_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported source type '{source_type}'. "
                f"Supported: {', '.join(sorted(self.SUPPORTED_TYPES))}"
            )

        if source_type == "github_repo":
            return clone_and_extract(url, **kwargs)

        raise RuntimeError("Unreachable")
