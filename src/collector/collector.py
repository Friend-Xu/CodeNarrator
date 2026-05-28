from src.models.common import SourceBundle
from src.collector.github import clone_and_extract


class SourceCollector:
    """Entry point for collecting source files from various input types."""

    SUPPORTED_TYPES = {"github_repo"}

    def collect(self, source_type: str, url: str, **kwargs) -> SourceBundle:
        """Collect source files from a given input.

        Args:
            source_type: One of 'github_repo'
            url: Source URL
            **kwargs: Extra args passed to the specific collector

        Returns:
            SourceBundle with extracted files
        """
        if source_type not in self.SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported source type '{source_type}'. "
                f"Supported: {', '.join(sorted(self.SUPPORTED_TYPES))}"
            )

        if source_type == "github_repo":
            return clone_and_extract(url, **kwargs)

        raise RuntimeError("Unreachable")
