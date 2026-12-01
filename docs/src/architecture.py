"""Architecture: the parts of JobNomi, what talks to what, and where the secrets live.

Taken from the code and the compose template: the Spring application serves the pages and the JSON
API from one origin; PostgreSQL holds the data in production (H2 on a local machine); scheduled work
inside the application reads employer boards and feeds and sends mail; secrets come from the
environment only (ProductionGuard checks them at start-up).
"""
from scene import Scene

c = Scene("architecture", 1240, 640, "JobNomi: the parts and how they talk")

W, H = 245, 128
X = [20, 338, 656, 974]
R0, R1 = 80, 300

c.node(X[0], R0, W, H, "Visitors and members", ["Candidates, employers, reviewers", "Pages and JSON over HTTPS"],
       "person")
c.node(X[1], R0, W, H, "JobNomi application", ["One Spring Boot process", "Pages, API, collectors, mail"],
       "module", "action")
c.store(X[2], R0, W, H, "Database", ["PostgreSQL in production", "H2 file on a local machine"])
c.node(X[3], R0, W, H, "Outside services", ["Job-board APIs and feeds", "SMTP server; employer sites"],
       "cloud")

c.node(X[1], R1, W, H, "Secrets", ["Passwords and the remember key", "Read from the environment only"],
       "shield", "decision")
c.node(X[2], R1, W, H, "Background work", ["Source reads, alerts and mail", "Scheduled inside the application"],
       "process", "action")

c.link([(X[0] + W, R0 + H / 2), (X[1], R0 + H / 2)])
c.label(X[0] + W + 36, R0 + H / 2 - 10, "HTTPS", 13)
c.link([(X[1] + W, R0 + H / 2), (X[2], R0 + H / 2)])
c.label(X[1] + W + 36, R0 + H / 2 - 10, "SQL", 13)
c.link([(X[2] + W / 2, R1), (X[2] + W / 2, R0 + H + 6)])
c.label(X[2] + W / 2 + 10, (R0 + H + R1) / 2 + 4, "reads and writes", 13, anchor="start")
c.link([(X[1] + W / 2, R1), (X[1] + W / 2, R0 + H + 6)])
c.label(X[1] + W / 2 + 10, (R0 + H + R1) / 2 + 4, "read at start", 13, anchor="start")
c.link([(X[2] + W, R1 + H / 2), (946, R1 + H / 2), (946, R0 + H / 2), (X[3], R0 + H / 2)])

c.note(20, 470, 1200, 150, [
    "The production profile refuses to start unless it uses PostgreSQL, secure session cookies and SMTP mail.",
    "It also needs a database password, a reviewer password of 16 characters or more and a public HTTPS address.",
    "The compose template reads secrets from a local .env file, which git ignores.",
    "The API listens on the loopback address, behind a trusted HTTPS proxy, and the container runs read-only.",
], title="What refuses to start, and where the secrets are")

c.finish("The visitor's browser talks to the JobNomi application over HTTPS. The application reads and writes "
         "PostgreSQL in production, or an H2 file locally. Background work inside the application reads employer "
         "boards and aggregator feeds and sends mail. Secrets are read from the environment at start-up, and the "
         "production profile refuses to start when they are missing or weak.")
