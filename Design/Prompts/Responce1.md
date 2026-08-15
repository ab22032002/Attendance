
__Design Decisions__
# 1. First, let's freeze the Version-1 scope

Your system has essentially **4 actors**:

| Actor               | Responsibility                                            |
| ------------------- | --------------------------------------------------------- |
| **Writer**          | Enters/updates attendance                                 |
| **Approver**        | Reviews and approves attendance                           |
| **Master Approver** | Approves attendance; cannot modify it                     |
| **DB Admin**        | Manages users, passwords/access, approvers, configuration |

The person could potentially have single role only.

SO what is the difference : 
**Writer** There is gonna be 4 Writers only Captain1 , Captain2, ViceCaptain1, Vicecaptain2
We cannot give the write access apart from this 

**Approver** there are weekly assigned approver means the DB Manager Must assign the approver every week for every session
There are gonna be **5 approvers per slot** {System Must be flexible to handle changes in numbers : So we'll implement it Using Class}

- The  Approvers Currently Should inherit from Employee class 
    1. MOD : [Manager of the Day] Assigned on Daily Basis : So this is only the assigned per week task for DB-Admin or there is another way by Giving the Principal the incharge of the allotment.
    The Other four are fixed Roles: 
    2. PET-Female
    3. PET-Male
    Additional : 
    A. Music Tacher
    **Master Approvers**
    4. Vice Principal
    5. Principal
    
What is the difference between the Approver and Master Approver : 
- Master approver could see and Approve many Attendance Using a checkbox method : 
- Both the Master Approvers Must see the Options of Approve many for Others It should be disable : 
    - So we can Reuse the interface : Approve Many will be disabled for others: 

Now the We're adding another Fucntionality of for the Master Approvers : 
- They Should Assign the MOD for the week from (Tuesday --> Monday ), Every Monday Night Vice Principal Should Submit this to principal

**Change in Approver** 
- There are 4 Events right : 
  - Morning PET : approvers --> 1,2,3,4,5
  - Morning Assembely --> 1,2,A,4,5
  - Evening PET : approvers --> 1,2,3,4,5
  - Evening Assembely --> 1,2,A,4,5

- There is a separate way in assining the approvers for **Sunday**

---

# 2. High-level architecture

For V1, I'd build this:

```text
                    ┌──────────────────────┐
                    │      Browser         │
                    │ React + TypeScript   │
                    │ Attendance UI        │
                    └──────────┬───────────┘
                               │ HTTPS
                               ▼
                    ┌──────────────────────┐
                    │    Backend API       │
                    │ Python + FastAPI     │
                    │                      │
                    │ Authentication       │
                    │ Authorization        │
                    │ Attendance Service   │
                    │ Approval Service     │
                    │ Version Service      │
                    │ Admin Service        │
                    └──────────┬───────────┘
                               │
                 ┌─────────────┴──────────────┐
                 │                            │
                 ▼                            ▼
        ┌─────────────────┐          ┌─────────────────┐
        │ Cloud Database  │          │ Object Storage  │
        │ PostgreSQL      │          │ Optional V1     │
        │                 │          │ backups/logs     │
        └─────────────────┘          └─────────────────┘
```

For your first version, **PostgreSQL is the database I would choose**.

You don't need MongoDB here.

Attendance is highly relational:

```text
User
  ↓
Role
  ↓
Attendance Entry
  ↓
Attendance Version
  ↓
Approval
  ↓
Final Attendance
```

That fits PostgreSQL extremely well.

---

# 3. The most important design decision

Don't make the frontend directly manipulate an "attendance table".

Instead:

```text
Frontend
   ↓
API
   ↓
Business Logic
   ↓
Database
```

For example:

```http
POST /attendance
```

The frontend sends:

```json
{
    "date": "2026-08-12",
    "session": "MORNING",
    "data": [...]
}
```

But the backend decides:

* Is this user authenticated?
* Is this user a writer?
* Is this the correct day?
* Is this the correct attendance session?
* Is this writer assigned to this session?
* Are approvals already completed?
* Is the attendance locked?
* Is `Total = Present + Leave + Sick + EX + Staff`?
* Should this be a new version?
* Should the previous data be inherited?

The browser should **never be trusted** for these decisions.

---

# 4. Your Attendance class idea is correct

You said:

> 4 times attendance per day
> All should inherit from the same class — Attendance.

I'd actually make this a core domain model.

Conceptually:

```text
                    Attendance
                         │
              ┌──────────┴──────────┐
              │                     │
       RegularAttendance      SundayAttendance
```

But I would be careful about creating unnecessary inheritance.

A better V1 design could be:

```python
class Attendance:
    date
    session
    day_type
    entries
    status
    created_by
    created_at
```

Where:

```text
day_type:

REGULAR
SUNDAY
```

and:

```text
session:

MORNING
AFTERNOON
EVENING
NIGHT
```

Then the system can determine:

```text
Wednesday
    ↓
REGULAR
    ↓
4 attendance sessions
```

while:

```text
Sunday
    ↓
SUNDAY
    ↓
Sunday-specific tracker
```

This is more extensible than creating:

```python
MondayAttendance
TuesdayAttendance
...
SundayAttendance
```

which would become painful later.

---

# 5. Your actual attendance grid

You described:

### 16 columns

These are presumably:

```text
             16 Groups / Classes / Houses / Sections
```

You will fill the actual names later.

And six rows:

```text
                    Column 1  Column 2 ... Column 16

Total
Present
Leave
Sick
EX
Staff
```

The critical constraint:

```text
Total =
Present
+ Leave
+ Sick
+ EX
+ Staff
```

This should be enforced **on the backend**.

Not just JavaScript.

For example:

```python
if total != present + leave + sick + ex + staff:
    raise ValidationError(...)
```

The frontend can also show:

```text
Total: 150

Present: 140
Leave:    5
Sick:     3
EX:       1
Staff:    1

Calculated: 150 ✓
```

But the backend remains authoritative.

---

# 6. The two Writer options

This is an important requirement.

You have:

### Option A

> Already fed the last entered data

### Option B

> Clean full

These should happen **when the writer starts an attendance entry**, not after they've started editing.

For example:

```text
                 Start Attendance
                       │
             ┌─────────┴─────────┐
             │                   │
      Use Previous Data       Clean Full
             │                   │
             ▼                   ▼
      Load last version       Empty grid
```

But there is one important distinction:

### "Already fed" should NOT mean copying arbitrary old data.

The backend should define:

```text
Previous valid attendance
        ↓
same attendance tracker
        ↓
same relevant session
        ↓
copy as initial working state
```

Then the writer changes only what has changed.

---

# 7. Attendance should have a lifecycle

This is probably the biggest thing missing from your current design.

Every attendance instance should have a **state**.

I'd use:

```text
DRAFT
   ↓
SUBMITTED
   ↓
APPROVAL_PENDING
   ↓
PARTIALLY_APPROVED
   ↓
APPROVED
   ↓
FINALIZED
```

Potentially:

```text
REJECTED
```

if you decide to allow rejection.

For V1, I'd include it even if the UI initially keeps it simple.

---

# 8. Why versioning is extremely important

Suppose:

### 8:00 AM

Writer enters:

```text
Present = 140
Leave   = 5
Sick    = 3
EX      = 1
Staff   = 1
```

This becomes:

```text
Version 1
Writer: Abhinav
Timestamp: 08:03:21
```

Then writer realizes:

```text
Sick = 4
Present = 139
```

Don't overwrite Version 1.

Create:

```text
Version 2
```

So:

```text
Attendance
│
├── Version 1
│   └── Writer signature
│
├── Version 2
│   └── Writer signature
│
├── Version 3
│   └── Writer signature
│
└── Final Version
    └── Finalized
```

This gives you a proper audit trail.

---

# 9. Digital signature — one important distinction

You said:

> Once attendance is written it should have the writer's digital signature with timestamp.

I would **not** initially implement a legal PKI-style digital signature.

For V1, implement an **application-level cryptographic signature**.

For example:

```text
Attendance Data
       +
Writer ID
       +
Timestamp
       +
Version ID
       ↓
SHA-256 / HMAC
       ↓
Signature
```

Conceptually:

```text
signature =
HMAC-SHA256(
    attendance_payload
    + writer_id
    + timestamp
    + version_id
)
```

Then the database stores:

```text
writer_id
timestamp
payload_hash
signature
```

This means you can later verify:

> "Has this attendance version been altered after it was written?"

That's a very valuable feature for this system.

---

# 10. But don't store passwords yourself in plaintext

Your DB Admin manages:

```text
User ID
Password
Access
Roles
```

But:

```text
password ≠ database plaintext
```

Store:

```text
password_hash
```

using a password hashing algorithm such as **Argon2id**.

So:

```text
User enters password
        ↓
Backend hashes/checks
        ↓
Compare with password_hash
        ↓
Authenticated
```

Never:

```text
password = "Abhinav123"
```

in the database.

---

# 11. Authentication architecture

For V1:

```text
Login
  ↓
POST /auth/login
  ↓
Backend
  ↓
Verify password
  ↓
Create session/token
  ↓
Browser
```

I'd prefer:

```text
Secure HttpOnly Cookie
```

for the web application rather than putting authentication tokens into `localStorage`.

Also use:

```text
HTTPS
Secure cookies
HttpOnly
SameSite
CSRF protection where applicable
Password hashing
Login rate limiting
```

These aren't "future scalability" features.

They're part of **V1 security**.

---

# 12. Authorization is more important than authentication

Authentication asks:

> Who are you?

Authorization asks:

> What are you allowed to do?

For example:

### Writer

```text
CREATE attendance
EDIT own active attendance
SUBMIT attendance
VIEW attendance
```

### Approver

```text
VIEW attendance
APPROVE attendance
CANNOT MODIFY attendance
```

### Master Approver

```text
VIEW attendance
APPROVE attendance
CANNOT MODIFY attendance
```

### DB Admin

```text
CREATE USER
DISABLE USER
RESET PASSWORD
ASSIGN ROLE
ASSIGN APPROVERS
VIEW AUDIT
```

The backend must enforce these.

---

# 13. Your Approver model

You said:

> Fix number of approvers per day + 2 master approvers

And:

> 2 master approvers can approve but not change attendance.

I'd model it like:

```text
Attendance
     │
     ├── Approver 1 ─── APPROVED
     │
     ├── Approver 2 ─── APPROVED
     │
     ├── Approver 3 ─── PENDING
     │
     ├── Master 1 ───── APPROVED
     │
     └── Master 2 ───── APPROVED
```

Then the system knows:

```text
required_approvals = N
```

and:

```text
approved_count >= required_approvals
```

means:

```text
FINALIZE
```

But you need to decide one business rule:

### Do all assigned approvers need to approve?

or

### Only N approvals are required?

Your statement currently sounds like **a fixed number of approvers**, so I would make this configurable:

```text
Required approvers = N
Master approvals = 2
```

and store the actual assignments for each week.

---

# 14. Weekly approver assignment

You gave a very specific requirement:

> Tuesday → Monday
> Update approver every week by EOD Monday.

That's actually a separate entity.

Something like:

```text
ApproverSchedule
----------------
week_start
week_end
approver_id
role
assigned_by
assigned_at
```

Example:

```text
Week:
11 Aug → 17 Aug

Approver:
A
B
C

Master:
X
Y
```

Once Tuesday begins, the schedule should effectively become **locked**.

The DB Admin can create the next week's schedule during Monday.

This prevents:

```text
Monday:
Approver A

Tuesday:
Oops, changed to Approver B

Wednesday:
Old attendance now has inconsistent permissions
```

---

# 15. Sunday's special attendance

I would not create an entirely separate application.

Instead:

```text
Attendance Configuration
```

determines the structure.

For example:

```text
Day Type
────────────
REGULAR
SUNDAY
```

Then:

```text
REGULAR
    ├── Session 1
    ├── Session 2
    ├── Session 3
    └── Session 4

SUNDAY
    ├── Sunday Session 1
    ├── Sunday Session 2
    ├── Sunday Session 3
    └── ...
```

This gives you flexibility without redesigning the database.

---

# 16. Database design

Here's the V1 database I'd start with.

```text
users
─────
id
username
password_hash
name
is_active
created_at
updated_at
```

### Roles

```text
roles
─────
id
name
```

```text
user_roles
──────────
user_id
role_id
```

---

### Attendance

```text
attendance
──────────
id
date
day_type
session
status
created_at
created_by
finalized_at
finalized_version_id
```

---

### Attendance versions

This is one of your most important tables.

```text
attendance_versions
────────────────────
id
attendance_id
version_number
data
created_by
created_at
payload_hash
digital_signature
```

For V1, `data` could potentially be JSONB.

For example:

```json
{
  "columns": {
    "column_01": {
      "total": 150,
      "present": 140,
      "leave": 5,
      "sick": 3,
      "ex": 1,
      "staff": 1
    }
  }
}
```

I'd actually consider JSONB here because your 16-column structure is essentially a configurable grid.

---

# 17. Approval table

```text
attendance_approvals
────────────────────
id
attendance_id
approver_id
approver_type
status
approved_version_id
approved_at
signature
```

This gives you something extremely important:

> **Which exact version did the approver approve?**

Suppose:

```text
Writer creates Version 3

Approver approves Version 3

Writer somehow creates Version 4
```

Now you know:

```text
Approver approved V3
```

not vaguely:

```text
Approver approved attendance
```

That's critical for auditability.

---

# 18. Audit log

I strongly recommend this even in V1.

```text
audit_log
──────────
id
user_id
action
entity_type
entity_id
timestamp
ip_address
metadata
```

Examples:

```text
LOGIN_SUCCESS
LOGIN_FAILED
ATTENDANCE_CREATED
ATTENDANCE_VERSION_CREATED
ATTENDANCE_SUBMITTED
ATTENDANCE_APPROVED
ATTENDANCE_FINALIZED
USER_CREATED
USER_DISABLED
APPROVER_ASSIGNED
```

Now if someone asks:

> Who changed this attendance?

you can answer.

---

# 19. Finalization

This is where your requirement becomes very interesting.

At the end of the day:

```text
Attendance
     ↓
All required approvals
     ↓
FINALIZED
     ↓
Final Version identified
     ↓
Immutable
```

After:

```text
FINALIZED
```

the system should reject:

```text
UPDATE
DELETE
```

for that attendance.

The database should effectively treat it as immutable.

---

# 20. Final record

I would store:

```text
attendance.finalized_version_id
```

Example:

```text
Attendance #1021

Version 1
Version 2
Version 3
Version 4 ← FINAL
```

Then:

```text
finalized_version_id = 4
```

This makes retrieval very simple.

---

# 21. The complete lifecycle

Your system now becomes:

```text
                    LOGIN
                      │
                      ▼
                AUTHENTICATE
                      │
                      ▼
              CHECK USER ROLE
                      │
                      ▼
             ATTENDANCE DASHBOARD
                      │
                      ▼
             SELECT ATTENDANCE
                      │
          ┌───────────┴────────────┐
          │                        │
          ▼                        ▼
   Previous Data              Clean Full
          │                        │
          └──────────┬─────────────┘
                     ▼
               EDIT ATTENDANCE
                     │
                     ▼
                 VALIDATE
                     │
        Total = P + L + S + EX + Staff
                     │
                     ▼
              CREATE VERSION
                     │
                     ▼
            DIGITAL SIGNATURE
                     │
                     ▼
                  SUBMIT
                     │
                     ▼
              APPROVAL PROCESS
                     │
          ┌──────────┴───────────┐
          ▼                      ▼
      Approvers            Master Approvers
          │                      │
          └──────────┬───────────┘
                     ▼
              APPROVAL COMPLETE
                     │
                     ▼
                 FINALIZE
                     │
                     ▼
             IMMUTABLE RECORD
```

That's a legitimate system design.

---

# 22. What the actual UI could look like

After login:

```text
┌─────────────────────────────────────────────────────────────┐
│ Attendance Tracker                    User: Abhinav   Logout │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ Date:       12 Aug 2026                                    │
│ Day:        Wednesday                                      │
│ Session:    Morning                                        │
│                                                             │
│ Entry Mode:                                                 │
│                                                             │
│  ○ Use Previous Attendance                                 │
│  ○ Clean Full                                              │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│             C1   C2   C3   C4 ... C16                     │
│                                                             │
│ Total       10   20   15   18 ...                          │
│ Present      9   18   13   17 ...                          │
│ Leave        1    1    1    0 ...                          │
│ Sick         0    1    1    1 ...                          │
│ EX           0    0    0    0 ...                          │
│ Staff        0    0    0    0 ...                          │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ Validation: ✓ All totals valid                             │
│                                                             │
│ [ Save Draft ]             [ Submit Attendance ]            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

For a writer.

An approver sees something different:

```text
┌─────────────────────────────────────────┐
│ Attendance #1021                        │
│ Version: 4                              │
│ Writer: Abhinav                         │
│ Written: 08:14:21                       │
│ Signature: VERIFIED ✓                   │
│                                         │
│ [Attendance Grid - READ ONLY]           │
│                                         │
│ Approvals:                              │
│ ✓ Approver A                            │
│ ✓ Approver B                            │
│ ○ Approver C                            │
│ ✓ Master A                              │
│ ○ Master B                              │
│                                         │
│             [ APPROVE ]                 │
└─────────────────────────────────────────┘
```

No editing controls.

---

# 23. Cloud deployment

Since you specifically want:

> DB in cloud and persistent

I'd do:

```text
Frontend
    ↓
Cloud hosting
    ↓ HTTPS
Backend
    ↓
Managed PostgreSQL
```

If you're comfortable with AWS, a clean V1 AWS architecture would be:

```text
                    Internet
                       │
                       ▼
                 CloudFront
                       │
                       ▼
                React Frontend
                       │
                       ▼
               FastAPI Backend
                       │
                       ▼
                 Amazon RDS
                  PostgreSQL
```

And optionally:

```text
             Amazon S3
                │
        backups / exports
```

You **do not need EC2 + manually installed PostgreSQL** for V1.

A managed PostgreSQL database is much better for this use case.

---

# 24. Persistence

The database should be the permanent source of truth.

Not:

```text
React state
localStorage
browser
```

Those are temporary.

Instead:

```text
                    PostgreSQL
                        │
       ┌────────────────┼─────────────────┐
       │                │                 │
   Attendance        Versions         Approvals
       │                │                 │
       └────────────────┼─────────────────┘
                        │
                   Audit Logs
```

If a user closes their laptop:

```text
No problem.
```

If they login tomorrow:

```text
GET /attendance/...
        ↓
PostgreSQL
        ↓
Same data
```

---

# 25. One thing I would NOT do yet

Don't build:

```text
Microservices
Kafka
Redis cluster
Kubernetes
Event-driven architecture
GraphQL
Multiple databases
AI
Mobile application
```

Not for V1.

You have a relatively controlled workload.

Build:

```text
React
   +
FastAPI
   +
PostgreSQL
```

well.

That will already demonstrate:

* OOP
* REST API
* authentication
* authorization
* relational DB design
* transactions
* validation
* audit logging
* cryptographic integrity
* version control
* cloud deployment
* security
* system design

That's a **very good project**.

---

# 26. There are 7 things you haven't explicitly defined yet

These are the decisions I would make **before writing code**.

### 1. What exactly is one attendance?

Is it:

```text
Date + Session
```

?

I'd recommend:

```text
Attendance = Date + Session
```

---

### 2. What are the four daily times?

For example:

```text
Morning
Afternoon
Evening
Night
```

with actual time windows.

---

### 3. What does "Staff" mean?

Is:

```text
Staff
```

a category of people included in Total?

Your mathematical constraint says yes, but we should define it precisely.

---

### 4. What happens when an approver rejects?

For V1:

```text
REJECT
  ↓
Writer notified
  ↓
New Version
  ↓
Approval again
```

would be my recommendation.

---

### 5. Can Writer modify after submission?

I'd say:

```text
DRAFT
    → editable

SUBMITTED
    → locked

REJECTED
    → new version allowed

APPROVED
    → locked

FINALIZED
    → permanently locked
```

This is clean.

---

### 6. What happens if an approver doesn't approve?

This needs a rule.

For example:

```text
Deadline = end of day
```

What happens then?

Does DB Admin override?

Does the attendance remain pending?

This needs to be explicitly defined.

---

### 7. What exactly does "4 times attendance per day" mean on Sunday?

You said Sunday has a different tracker.

So we need:

```text
Regular day:
4 × attendance

Sunday:
???
```

The system architecture can support either, but the business rule needs to be defined.

---

# 27. The V1 system boundary

I would freeze V1 as:

```text
┌──────────────────────────────────────────────┐
│              ATTENDANCE TRACKER              │
│                                              │
│ Authentication                               │
│      ↓                                       │
│ Role Based Authorization                     │
│      ↓                                       │
│ Attendance Entry                             │
│      ↓                                       │
│ Validation                                   │
│      ↓                                       │
│ Versioning                                   │
│      ↓                                       │
│ Writer Signature + Timestamp                 │
│      ↓                                       │
│ Approval Workflow                            │
│      ↓                                       │
│ Master Approval                              │
│      ↓                                       │
│ Finalization                                 │
│      ↓                                       │
│ Immutable Historical Record                  │
│      ↓                                       │
│ Audit Log                                    │
│                                              │
└──────────────────────────────────────────────┘
```

And the infrastructure:

```text
React
  │
 HTTPS
  │
FastAPI
  │
SQLAlchemy
  │
PostgreSQL
  │
AWS RDS
```

---

## My recommendation for our next step

**Don't start coding yet.**

We should first create the **actual System Design specification** for this V1:

1. **Actors & permissions**
2. **Use-case diagram**
3. **Complete attendance state machine**
4. **Database ER diagram**
5. **Database tables + relationships**
6. **REST API endpoints**
7. **Authentication/security design**
8. **Versioning + digital-signature design**
9. **Approval workflow**
10. **AWS deployment architecture**
11. **Frontend page/component structure**
12. **Exact V1 folder structure**

Once those are frozen, we can implement it **layer by layer**, rather than discovering architectural problems while coding.

And importantly, we'll keep **Sunday/regular-day differences, weekly approver assignment, 16×6 grid, version history, and final immutable attendance** as first-class requirements—not bolt them on later.
