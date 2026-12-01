"""Workflow: from a source to a listing a candidate can find, and the reviewer step between them.

Order taken from the code: SourceSync and SyncService read a board, a feed or a company post
and store each listing with its evidence (JobService.importRecords); an employer's own listing
publishes at once when its board is set to publish or its company is verified (autoPublish);
anything else waits in the reviewer queue; the public search reads only what is still valid.
"""
from scene import Scene

c = Scene("workflow-listing", 1240, 700, "From a source to a listing, and the reviewer step between")

W, H = 245, 128
X = [20, 338, 656, 974]
R0, R1, R2 = 80, 236, 392
MID0, MID1, MID2 = R0 + H / 2, R1 + H / 2, R2 + H / 2

# The three kinds of source, one above the other.
c.node(X[0], R0, W, H, "Employer boards", ["Greenhouse, Lever, Ashby, Workday", "Registered with an evidence link"],
       "browser")
c.node(X[0], R1, W, H, "Company posts", ["Written on JobNomi by a company", "Verified: published at once"], "file")
c.node(X[0], R2, W, H, "Aggregator feeds", ["Jobicy, Remote OK, Himalayas,", "Arbeitnow: a relayed claim"], "cloud")

# Collection and storage.
c.node(X[1], R1, W, H, "Collect and store", ["Stores each listing with its link,", "dates and workplace type"],
       "process", "action")

# Two ways out of the collector.
c.node(X[2], R0, W, H, "Published now", ["Employer's own board or post,", "set to publish: no reviewer"],
       "shield", "result")
c.node(X[2], R2, W, H, "Waits for a reviewer", ["Feeds, unverified company posts,", "boards not set to publish:",
                                            "a person decides"], "person", "decision")

# Where both paths meet.
c.node(X[3], R1, W, H, "Listed in search", ["Each listing has a set validity", "Never listed past 90 days"],
       "browser", "data")

c.link([(X[0] + W, MID0), (301, MID0), (301, MID1), (X[1], MID1)])
c.link([(X[0] + W, MID1), (X[1], MID1)])
c.link([(X[0] + W, MID2), (301, MID2), (301, MID1), (X[1], MID1)])
c.link([(X[1] + W, MID1), (620, MID1), (620, MID0), (X[2], MID0)])
c.link([(X[1] + W, MID1), (620, MID1), (620, MID2), (X[2], MID2)])
c.link([(X[2] + W, MID0), (937, MID0), (937, MID1), (X[3], MID1)])
c.link([(X[2] + W, MID2), (937, MID2), (937, MID1), (X[3], MID1)])

c.step(283, MID0 + 22, 1)
c.step(603, MID1 + 22, 2)
c.step(916, MID2 + 22, 3)
c.step(952, MID1 - 78, 4)

c.note(20, 552, 1200, 150, [
    "A relayed listing is not shown until a reviewer approves it with evidence, and the approval lapses after 48 hours.",
    "A reviewer's hold or exclusion is never overridden by automation. A role past 90 days is not listed, whoever approves it.",
    "A feed saying a role is active does not prove its location, identity or terms, so that alone renews nothing.",
    "Closure: a board read in full closes the roles it no longer lists. A failed read closes nothing.",
], role="note", title="Where it stops, by design")

c.finish("Three kinds of source feed one collector. The collector stores each listing with its link, dates and "
         "workplace type. An employer's own board or verified company post publishes at once. Anything else, "
         "including every aggregator feed, waits in the reviewer queue until a person approves it. The public "
         "search lists only listings that are still valid and are not past 90 days. The flow stops for a "
         "relayed listing until a reviewer decides, and for any role past 90 days.")
