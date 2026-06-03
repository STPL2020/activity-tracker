Here’s a clear **Statement of Work (SOW)** for your Mac activity tracking + timesheet generation tool.

---

# 📄 Statement of Work (SOW)

## Project: macOS Multi-Project Activity & Timesheet Tracker

## 1. Project Overview

This project is to build a macOS desktop application that automatically tracks user work activity across multiple projects and tools (IDEs, browsers, communication apps) and generates structured timesheets and daily/weekly reports.

The system will help users who switch between multiple projects in a single day by automatically capturing work evidence such as active applications, window titles, browser activity, screenshots, and development activity (Git).

---

## 2. Objectives

* Automatically track user activity across multiple projects
* Reduce manual effort in creating timesheets
* Identify tickets, features, and project work automatically
* Support multi-project and overlapping work contexts
* Generate accurate daily and weekly work reports
* Provide optional manual editing for corrections

---

## 3. Scope of Work

### 3.1 In-Scope Features

#### A. Activity Tracking

* Track active application (VS Code, Chrome, Brave, Arc, etc.)
* Track active window title
* Track active time per application/window
* Detect idle vs active time

---

#### B. Multi-Monitor Support

* Capture screenshots from all connected displays
* Timestamped capture every configurable interval (default: 5 minutes)
* Store screen metadata (display index, resolution)

---

#### C. Screenshot System

* Periodic screenshot capture
* Compression and storage optimization
* Optional OCR processing for text extraction
* Sensitive app exclusion list (privacy controls)

---

#### D. Browser Tracking (via extension)

* Capture active tab URL
* Capture tab title
* Detect Jira/Linear/GitHub tickets
* Support multiple browsers:

  * Chrome
  * Brave
  * Arc

---

#### E. Developer Activity Tracking

* Git repository detection
* Commit tracking
* Branch activity logging
* File change context (optional advanced feature)

---

#### F. Project & Ticket Mapping

* Auto-detect project names from:

  * Jira tickets
  * Git repo names
  * URLs
  * Keywords in window titles
* Maintain mapping rules and learned associations

---

#### G. Data Processing Engine

* Aggregate raw activity into time blocks
* Assign confidence score to each project attribution
* Detect overlapping/multi-project work
* Generate structured activity timeline

---

#### H. Reporting System

* Daily timesheet generation
* Weekly summary report
* Project-wise time breakdown
* Ticket-wise activity summary
* Feature/work description generation

Example output:

* Project A → 4h 20m
* Project B → 2h 10m
* Support/Meetings → 1h 30m

---

#### I. AI Summarization Layer (Optional but recommended)

* Convert raw logs into readable work summaries
* Identify:

  * Features implemented
  * Bugs fixed
  * PRs reviewed
  * Tickets worked on

---

#### J. Manual Review Interface

* Edit generated timesheets
* Merge/split time blocks
* Reassign projects
* Add missing work descriptions

---

## 4. Out of Scope

* Employee surveillance / monitoring other users
* Cloud-based tracking without user consent
* Keystroke logging (not included for privacy reasons)
* Remote monitoring of other devices
* Hidden/background stealth recording without user awareness

---

## 5. Technical Architecture

### Client Application (macOS)

* Language: Python / Swift (TBD)
* Menu bar app
* Background daemon for tracking

### Data Storage

* SQLite local database
* Optional encrypted storage layer

### Modules

```
Activity Tracker
├── Window Monitor
├── App Tracker
├── Idle Detector
├── Screenshot Engine
├── Browser Extension Listener
├── Git Tracker
├── OCR Engine
├── Project Classifier
└── Report Generator
```

---

## 6. Technology Stack

* macOS APIs (Accessibility + Screen Recording)
* Python (MVP) or Swift (production version)
* SQLite database
* OpenCV / Tesseract OCR (optional)
* Browser Extension (JavaScript)
* Optional AI API for summarization

---

## 7. Deliverables

### Phase 1 (MVP)

* Activity tracker (apps + window titles)
* Screenshot capture system (multi-monitor)
* SQLite logging system
* Basic daily report generator

---

### Phase 2

* Browser extension integration
* Git integration
* Project/ticket detection engine
* Improved reporting system

---

### Phase 3

* AI-based summarization
* Confidence-based time allocation
* Manual review UI
* Optimization & compression system

---

## 8. Timeline (Estimated)

| Phase                      | Duration  |
| -------------------------- | --------- |
| MVP Core Tracking          | 1–2 weeks |
| Browser + Git Integration  | 1–2 weeks |
| Reporting + Classification | 1 week    |
| AI + UI polishing          | 1–2 weeks |

Total: **4–7 weeks**

---

## 9. Assumptions

* User works on macOS with required permissions granted
* User allows screen recording and accessibility access
* Internet available for optional AI features
* User actively works across multiple projects daily

---

## 10. Risks & Considerations

* High storage usage from screenshots
* Privacy concerns with screen capture
* Incorrect project classification in multi-task scenarios
* macOS permission restrictions
* Browser extension limitations (especially Arc updates)

---

## 11. Success Criteria

The system is successful if:

* ≥ 85% of work time is correctly attributed to projects
* Daily timesheet generation requires < 5 minutes of manual correction
* User can identify what they worked on each day without memory recall
* Supports multiple concurrent projects without confusion
