# Revenue Intelligence Agent

An AI-powered business analytics application that converts natural-language business questions into validated SQL queries, executes them against a MySQL revenue database, and returns concise business insights.

## Overview

The Revenue Intelligence Agent allows a business user to ask questions such as:

- Which country generated the most revenue in 2020?
- What are the top 2 countries by revenue?
- Which product has the highest revenue per unit?
- Which product has the lowest revenue per unit?
- How did revenue change from 2019 to 2020?
- Which products are underperforming based on margin?

The application combines deterministic SQL logic, OpenAI-based SQL generation, SQL validation, MySQL execution, and business-insight generation.

## Architecture

```text
User Question
      |
      v
   app.py
      |
      v
sql_generator.py
      |
      v
sql_validator.py
      |
      v
   database.py
      |
      v
     MySQL
      |
      v
insight_generator.py
      |
      v
Business Answer