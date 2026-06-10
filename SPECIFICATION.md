# Kudos System Specification

**Project:** Internal Employee Kudos Portal  
**Author:** Graduate Developer, Datacom  
**Status:** Approved  
**Date:** 2024-01-15  

---

## Functional Requirements

### User Stories

1. **As a logged-in user**, I can select a colleague from a dropdown list so that I can direct my appreciation to the right person.
2. **As a logged-in user**, I can write a short message of appreciation (max 500 characters) so that I can express why I'm giving kudos.
3. **As a logged-in user**, I can submit my kudos so that it gets saved and displayed publicly on the dashboard feed.
4. **As a logged-in user**, I can view a public feed of all recent kudos on the main dashboard so that the whole team can celebrate achievements.
5. **As an administrator**, I can hide or delete inappropriate kudos messages so that the feed remains respectful and professional.
6. **As a logged-in user**, I cannot give kudos to myself so that the system maintains integrity.
7. **As a logged-in user**, I receive an error if I submit an empty message or select no recipient so that data quality is maintained.

### Acceptance Criteria

#### User Story 1 & 2 — Kudos Submission Form
- Dropdown lists all active users except the currently logged-in user
- Message field accepts plain text only, max 500 characters
- Character counter shown below the message field
- Both fields are required; form cannot be submitted without them

#### User Story 3 — Submission & Storage
- On submit, kudos is saved to the database with `is_visible = true` by default
- Duplicate submissions (same sender, receiver, message within 60 seconds) are rejected
- User sees a success message after submission
- Feed updates to show the new kudos immediately

#### User Story 4 — Public Feed
- Feed displays kudos in reverse chronological order (newest first)
- Each feed item shows: sender name, recipient name, message, and timestamp
- Only kudos where `is_visible = true` are shown
- Feed is paginated (10 items per page)

#### User Story 5 — Admin Moderation
- Admin dashboard lists all kudos including hidden ones
- Admin can toggle `is_visible` to hide/unhide a kudos
- Admin can permanently delete a kudos
- Each moderation action records `moderated_by`, `moderated_at`, and `reason_for_moderation`
- Non-admin users cannot access moderation endpoints

#### Edge Cases Handled
- Spam: duplicate submission within 60 seconds is blocked
- Inappropriate content: admin can hide immediately; message is not deleted so audit trail is preserved
- Empty/whitespace-only messages are rejected at both frontend and backend
- Users who are deactivated do not appear in the recipient dropdown

---

## Technical Design

### Database Schema

#### Table: `users`
| Field | Type | Constraints |
|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT |
| `username` | VARCHAR(50) | UNIQUE, NOT NULL |
| `email` | VARCHAR(100) | UNIQUE, NOT NULL |
| `password_hash` | VARCHAR(255) | NOT NULL |
| `is_admin` | BOOLEAN | DEFAULT false |
| `is_active` | BOOLEAN | DEFAULT true |
| `created_at` | DATETIME | DEFAULT CURRENT_TIMESTAMP |

#### Table: `kudos`
| Field | Type | Constraints |
|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT |
| `sender_id` | INTEGER | FOREIGN KEY → users.id, NOT NULL |
| `recipient_id` | INTEGER | FOREIGN KEY → users.id, NOT NULL |
| `message` | TEXT | NOT NULL, MAX 500 chars |
| `is_visible` | BOOLEAN | DEFAULT true |
| `moderated_by` | INTEGER | FOREIGN KEY → users.id, NULLABLE |
| `moderated_at` | DATETIME | NULLABLE |
| `reason_for_moderation` | TEXT | NULLABLE |
| `created_at` | DATETIME | DEFAULT CURRENT_TIMESTAMP |

**Constraints:**
- `sender_id != recipient_id` (enforced at application level)
- Index on `created_at` for fast feed queries
- Index on `is_visible` for filtered feed queries

### API Endpoints

#### Authentication
| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| POST | `/api/auth/login` | Login with username + password | No |
| POST | `/api/auth/logout` | Logout current session | Yes |
| GET | `/api/auth/me` | Get current logged-in user | Yes |

#### Users
| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| GET | `/api/users` | Get list of all active users (for dropdown) | Yes |

#### Kudos
| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| GET | `/api/kudos` | Get paginated public feed (`is_visible=true` only) | Yes |
| POST | `/api/kudos` | Submit a new kudos | Yes |

#### Admin — Moderation
| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| GET | `/api/admin/kudos` | Get all kudos including hidden | Admin only |
| PATCH | `/api/admin/kudos/:id` | Toggle `is_visible`, add moderation reason | Admin only |
| DELETE | `/api/admin/kudos/:id` | Permanently delete a kudos | Admin only |

#### Request / Response Examples

**POST /api/kudos**
```json
Request:  { "recipient_id": 3, "message": "Amazing work on the deploy!" }
Response: { "id": 42, "sender": "Alice", "recipient": "Bob", "message": "...", "created_at": "..." }
```

**PATCH /api/admin/kudos/:id**
```json
Request:  { "is_visible": false, "reason_for_moderation": "Inappropriate language" }
Response: { "id": 42, "is_visible": false, "moderated_by": 1, "moderated_at": "..." }
```

### Frontend Components

```
App
├── LoginPage
│   └── LoginForm
├── Dashboard (protected)
│   ├── NavBar
│   ├── KudosForm
│   │   ├── RecipientDropdown
│   │   ├── MessageInput (with character counter)
│   │   └── SubmitButton
│   └── KudosFeed
│       ├── KudosCard (×n)
│       └── Pagination
└── AdminDashboard (admin only)
    ├── NavBar
    └── ModerationTable
        ├── KudosRow (×n)
        │   ├── ToggleVisibilityButton
        │   └── DeleteButton
        └── Pagination
```

### Security Considerations
- Passwords hashed using `bcrypt` (min 12 rounds)
- Session tokens stored in HTTP-only cookies (not localStorage)
- All API inputs sanitised to prevent XSS
- Admin routes protected by server-side role check (not just frontend)
- Rate limiting on POST `/api/kudos` — max 10 submissions per user per hour
- CSRF protection on all state-changing endpoints

### Performance Considerations
- Feed query uses `LIMIT 10 OFFSET n` with index on `created_at`
- User list cached for 60 seconds (doesn't change often)
- Timestamps stored in UTC, converted to local time on frontend

### Error Handling & Logging
- All API errors return `{ "error": "human readable message", "code": "ERROR_CODE" }`
- 401 for unauthenticated, 403 for unauthorised, 422 for validation errors
- Server logs all moderation actions with admin ID, timestamp, and target kudos ID

---

## Implementation Plan

### Phase 1 — Project Setup
- [ ] 1.1 Initialise project folder structure
- [ ] 1.2 Set up backend (Python/Flask or Node/Express)
- [ ] 1.3 Set up frontend (HTML/CSS/JS or React)
- [ ] 1.4 Configure SQLite database and run schema migrations

### Phase 2 — Authentication
- [ ] 2.1 Build `users` table and seed with test users
- [ ] 2.2 Implement login/logout endpoints
- [ ] 2.3 Implement session middleware to protect routes
- [ ] 2.4 Build LoginPage frontend

### Phase 3 — Core Kudos Feature
- [ ] 3.1 Implement GET `/api/users` endpoint
- [ ] 3.2 Implement POST `/api/kudos` endpoint with validation
- [ ] 3.3 Implement GET `/api/kudos` endpoint with pagination
- [ ] 3.4 Build KudosForm component
- [ ] 3.5 Build KudosFeed component

### Phase 4 — Admin Moderation
- [ ] 4.1 Implement admin middleware (role check)
- [ ] 4.2 Implement PATCH and DELETE `/api/admin/kudos/:id`
- [ ] 4.3 Build AdminDashboard and ModerationTable

### Phase 5 — Testing & Hardening
- [ ] 5.1 Unit tests for all API endpoints
- [ ] 5.2 Test duplicate submission blocking
- [ ] 5.3 Test admin-only route protection
- [ ] 5.4 Manual end-to-end testing

### Phase 6 — Deployment
- [ ] 6.1 Add `.gitignore` and environment variable config
- [ ] 6.2 Write `README.md` with setup instructions
- [ ] 6.3 Push to public GitHub repository

### Dependencies Between Tasks
- Phase 2 must complete before Phase 3 (auth required on kudos routes)
- Phase 3 (backend) must complete before Phase 3 (frontend)
- Phase 4 requires Phase 2 (admin role check) and Phase 3 (kudos table)

### Testing Strategy
- Backend: `pytest` for all API endpoint unit tests
- Frontend: manual testing in browser
- Moderation: test that non-admin users receive 403 on admin routes

### Deployment Notes
- Environment variables: `SECRET_KEY`, `DATABASE_URL`
- Database migrations run on first start
- Static frontend served by Flask from `/static` folder
