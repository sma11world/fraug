"""The ways people use fraug, each a thin translator over the engine (spec/SPEC-surfaces.md).

studio.py    every action a person can ask for, shared by the page and chat
desk.py      approving and publishing
app.py       what the page can do: studio, desk and review, answered as JSON
page.py      the local page: routes and checks (`fraug run`)
mcp.py       the chat tools for Claude or any MCP client (`fraug mcp`)
batch.py     many SKINs at once (`fraug batch`, paid)
bakeoff.py   compare candidate models (`fraug bakeoff`, paid)
static/      the page's HTML
"""
