# Agentic Data Analyst

Ask about **speedruns by humans and AI agents** in five RetroSpeedLab games: best times, AI progress over time, per-level splits, resets and DNFs, and how the games and the AI's methods work.

**How an answer is made:** for how things work, the assistant searches the demo's documentation pages and cites them. For numbers, it looks up the tables it needs and writes a SQL query, a second **SQL Reviewer** agent checks it, and only then **DuckDB** runs it. Open the *Analyst* step under an answer to see the flow, the passages and the SQL. Ask for a table or a chart when you want one.

- Claude never reads the tables directly. Every number in an answer comes from the rows of the SQL in its details.
- When neither the pages nor the data hold the answer, the assistant says so instead of guessing.
- Queries are read-only and sandboxed: the data cannot be changed, and no other files or the network can be reached.
- Each answer and each chat has a cost limit; the cost is shown under every answer.
- The data and pages are synthetic: the games are named after RetroSpeedLab's, but the levels, rules, runners, AI agents and runs are invented.
