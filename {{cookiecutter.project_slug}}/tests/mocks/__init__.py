{% if cookiecutter.cache_backend != 'none' -%}
from .cache import MockCacheBackend

__all__ = ["MockCacheBackend"]
{%- endif %}
