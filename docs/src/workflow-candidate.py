"""Workflow: how a candidate searches, saves a role or a search, and is alerted.

Order taken from the code: the public search applies the publication gate (JobSearchService.publicAt);
saving a job or a search needs a signed-in account; a saved search keeps only the known filters
(SavedSearchService.filters); SavedSearchService.sendDue runs every 15 minutes, finds searches
that are due (daily after 24 hours, weekly after 7 days), searches for roles found since the last
send, moves the window on, and queues the email in the mail outbox.
"""
from scene import Scene

c = Scene("workflow-candidate", 1240, 600, "How a candidate searches, saves and is alerted")

W, H = 245, 128
X = [20, 338, 656, 974]
R0, R1 = 80, 300
MID0, MID1 = R0 + H / 2, R1 + H / 2

# Top row, left to right: search, read, save.
c.node(X[0], R0, W, H, "Search", ["Keyword, place, source, date,", "workplace, type, salary and more"],
       "browser", "input")
c.node(X[1], R0, W, H, "Results", ["Only listings that are valid now", "and dated within 90 days"], "module", "action")
c.node(X[2], R0, W, H, "Role page", ["Description, requirements and", "the dates, with their basis"], "file", "action")
c.node(X[3], R0, W, H, "Sign in and save", ["Saving needs a verified account;", "browsing never does"], "person",
       "action")

# Bottom row, right to left: the alert loop.
c.node(X[3], R1, W, H, "Save the search", ["Keeps its filters; daily, weekly", "or off. Needs a keyword or filter"],
       "file", "data")
c.node(X[2], R1, W, H, "Check due searches", ["Every 15 minutes the service", "finds searches that are due"],
       "process", "action")
c.node(X[1], R1, W, H, "Alert email", ["Up to ten new roles, with links", "Queued in a mail outbox"], "plug", "action")
c.node(X[0], R1, W, H, "Candidate reads it", ["Opens a role, changes the", "alert or stops it in account"], "person",
       "result")

for i, n in enumerate([1, 2, 3]):
    c.link([(X[i] + W, MID0), (X[i + 1], MID0)])
    c.step(X[i] + W + 36, MID0 + 24, n)
c.link([(X[3] + W / 2, R0 + H), (X[3] + W / 2, R1)])
c.step(X[3] + W / 2 + 24, (R0 + H + R1) / 2, 4)
for n, i in enumerate([3, 2, 1], start=5):
    c.link([(X[i], MID1), (X[i - 1] + W, MID1)])
    c.step(X[i] - 36, MID1 + 24, n)

c.note(20, 452, 1200, 130, [
    "Browsing never needs an account. Saved jobs and searches do, and an address that is not verified gets no alerts.",
    "A search with no keyword and no filter cannot be saved. Applying leaves JobNomi for the employer's or source's site.",
    "A quiet period sends nothing, and the search window still moves on, so a later alert covers only roles found after it.",
    "A role past 90 days is not in search or in an alert. Accounts are not offered in some countries; browsing stays open.",
], title="Where it stops, by design")

c.finish("A candidate searches the public listings, opens a role, and saves it after signing in. A saved search "
         "keeps its known filters and a daily, weekly or off frequency. Every 15 minutes the service finds "
         "searches that are due, sends an email with up to ten roles found since the last send, and moves the "
         "window on. The flow stops for browsing without an account, for an unverified address, for a search "
         "with no filter, and for roles past 90 days.")
