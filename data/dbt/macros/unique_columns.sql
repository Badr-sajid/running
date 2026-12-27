{% test unique_columns(model, columns) %}
-- No two rows share these columns (a small stand-in for dbt_utils, no package to fetch).
select {{ columns | join(', ') }}
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
