{#- Proof for story 1.4: dbt must never be able to write into `app`.
    `dbt run-operation try_write_app` is expected to FAIL. -#}
{% macro try_write_app() %}
    {% do run_query("create table app.public.dbt_intrusion (i integer)") %}
{% endmacro %}
