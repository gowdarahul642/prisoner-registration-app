# Prisoner Self-Registration & Rehabilitation System

A modern, government-style web application built with Python Flask, ReportLab, and Vanilla JavaScript. This portal enables secure prisoner self-registration, generates a PDF dossier with an embedded photograph, and stores structured prisoner profiles as JSON files.

---

## Key Features

- **Government-Grade UI**: Responsive interface built with CSS grid and semantic HTML.
- **Dynamic File Generation**: Converts registration entries into formatted ReportLab PDF dossiers.
- **Image Processing**: Validates, crops, and renders passport-size photographs using Pillow.
- **No Database Dependency**: Operates entirely on JSON records stored on the filesystem.
- **Automated Validation**: Real-time age calculation from DOB, 10-digit phone validation, future date prevention, and uniqueness checks on Prison Numbers.

---

## Installation & Setup Guide

### 1. Prerequisites
Ensure you have **Python 3.9+** installed on your system.

### 2. Clone / Setup Project Structure
Create the project folder and navigate into it:

```bash
mkdir Prison_Rehabilitation_System
cd Prison_Rehabilitation_System