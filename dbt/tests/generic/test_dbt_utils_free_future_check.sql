-- No game can be dated in the future (would break point-in-time features).
{% test dbt_utils_free_future_check(model, column_name) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} > now() + interval 1 day
{% endtest %}
