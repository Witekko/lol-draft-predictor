-- Patch must be text like "16.20" (two digits after the dot). Catches "16.2" from numeric parsing.
{% test patch_format(model, column_name) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} is not null
  and not regexp_matches({{ column_name }}, '^\d{2}\.\d{2}$')
{% endtest %}
