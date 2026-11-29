{#-
    Attaches the column masking policies (created by snowflake/09_privacy.sql) after a model builds.
    dbt re-creates tables and views on every run, which removes their policies, so this runs as a
    post-hook each time. Snowflake only: on other adapters, or with var('apply_masking') false, it does nothing.

    Usage in a model:
      {{ config(post_hook="{{ apply_masking({'gender': 'string', 'employee_age': 'number'}) }}") }}
-#}
{% macro apply_masking(columns) %}
    {%- if execute and target.type == 'snowflake' and var('apply_masking', true) -%}
        {%- set kind = 'view' if model.config.materialized == 'view' else 'table' -%}
        {%- for column, data_type in columns.items() -%}
            {%- set policy = 'MASK_PII_NUMBER' if data_type == 'number' else 'MASK_PII_STRING' -%}
            {%- do run_query("alter " ~ kind ~ " " ~ this ~ " modify column " ~ column
                             ~ " set masking policy " ~ target.database ~ ".GOVERNANCE." ~ policy ~ " force") -%}
        {%- endfor -%}
    {%- endif -%}
    select 1
{% endmacro %}
