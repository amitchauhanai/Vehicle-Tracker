# 🚦 Traffic Sentinel
### AI-Powered Multi-Camera Vehicle Detection, Recognition and Tracking System

## 📌 Project Overview

Traffic Sentinel is an AI-powered intelligent traffic monitoring system designed to detect, recognize, and track vehicles across multiple CCTV cameras.

The system integrates Computer Vision, Machine Learning, Deep Learning, and real-time backend technologies to provide centralized vehicle monitoring and traffic analysis.

Unlike traditional CCTV monitoring systems that operate independently, Traffic Sentinel aims to connect multiple camera feeds and identify vehicles across different camera locations. It processes video streams, detects and classifies vehicles, extracts registration numbers using Automatic Number Plate Recognition (ANPR), and maintains vehicle identities across camera networks.

The platform consists of three major components: an AI/ML module for intelligent visual processing, a FastAPI backend for data management and real-time communication, and a web-based frontend for monitoring and visualization.

## 🎯 Problem Statement

Traditional traffic monitoring systems rely heavily on manual observation and independent CCTV camera feeds. Monitoring vehicles across multiple locations, identifying the same vehicle at different cameras, and retrieving historical vehicle information can be challenging and time-consuming.

Traffic Sentinel aims to address these challenges by developing an integrated AI-powered platform that automates vehicle detection, recognition, and cross-camera tracking while providing a centralized interface for traffic monitoring.

## 🎯 Project Objectives

- Automate vehicle detection and classification using AI.
- Recognize vehicle registration numbers using OCR.
- Track vehicles across multiple CCTV camera locations.
- Maintain vehicle identities across camera observations.
- Provide real-time vehicle monitoring through a centralized dashboard.
- Store and retrieve vehicle detection history.
- Visualize camera locations and associated vehicle observations.
- Support traffic analysis through historical data and analytics.

## ✨ Key Features

### 1. AI-Powered Vehicle Detection
Detects vehicles from CCTV/IP camera video streams using computer vision models.

### 2. Vehicle Classification
Classifies detected vehicles into categories such as cars, motorcycles, buses, and trucks.

### 3. Automatic Number Plate Recognition (ANPR)
Extracts vehicle registration numbers from detected vehicle images using OCR.

### 4. Multi-Camera Vehicle Tracking
Maintains vehicle identities across different camera locations using cross-camera vehicle re-identification.

### 5. Real-Time Monitoring
Provides updated vehicle information and camera status through real-time communication.

### 6. Vehicle Detection History
Maintains historical records of vehicle observations, including camera identification and timestamps.

### 7. Interactive Camera Map
Displays camera locations and camera-associated vehicle observations on a geographical map.

### 8. Traffic Analytics
Provides vehicle counts, vehicle-class distribution, and historical traffic activity insights.

## 🏗️ System Architecture

Traffic Sentinel follows a modular architecture consisting of four major layers.

```text
             CCTV / IP Cameras
                     |
                     v
              AI/ML MODULE
          +--------------------+
          | Vehicle Detection  |
          | Classification     |
          | Number Plate OCR   |
          | Local Tracking     |
          | Cross-Camera Re-ID |
          +--------------------+
                     |
              Vehicle Snapshots
                     |
                     v
              FASTAPI BACKEND
          +--------------------+
          | Snapshot Ingestion |
          | Data Validation    |
          | Camera Management  |
          | REST APIs          |
          | WebSocket Events   |
          +--------------------+
                     |
                     v
              POSTGRESQL DB
          +--------------------+
          | Camera Records     |
          | Vehicle Records    |
          | Detection History  |
          | Tracking Records   |
          +--------------------+
                     |
              REST / WebSocket
                     |
                     v
              WEB FRONTEND
          +--------------------+
          | Live Dashboard     |
          | Camera Monitoring  |
          | Vehicle Search     |
          | Detection History  |
          | Interactive Map    |
          | Traffic Analytics  |
          +--------------------+
```

## ⚙️ Technology Stack

| Component | Technologies |
|---|---|
| Programming Language | Python |
| Artificial Intelligence | Machine Learning, Deep Learning |
| Computer Vision | OpenCV |
| Vehicle Detection | Object Detection Models |
| Number Plate Recognition | OCR |
| Backend Framework | FastAPI |
| Database | PostgreSQL |
| Communication | REST APIs, WebSockets |
| Frontend | Web Technologies |
| Version Control | Git, GitHub |

*The specific models and frontend frameworks will be documented as the implementation is finalized.*

## 🔄 System Workflow

1. **Camera Input:** CCTV/IP cameras provide video streams to the AI/ML module.
2. **Vehicle Detection:** The AI system detects vehicles appearing in camera frames.
3. **Vehicle Classification:** Detected vehicles are classified into different vehicle categories.
4. **Number Plate Recognition:** OCR extracts registration numbers from vehicle images.
5. **Vehicle Tracking:** Local tracking assigns camera-specific tracking IDs, while cross-camera re-identification attempts to maintain a global vehicle identity.
6. **Data Transmission:** The AI module sends structured vehicle snapshots to the FastAPI backend.
7. **Data Management:** The backend validates incoming data and stores camera, vehicle, and detection information in PostgreSQL.
8. **Real-Time Updates:** REST APIs and WebSockets deliver information to the frontend.
9. **Visualization:** The dashboard displays camera status, current vehicle observations, detection history, maps, and analytics.

## 🧩 Project Modules

### 1. AI/ML Module

Responsible for processing video streams and extracting vehicle-related information.

Main responsibilities:
- Vehicle detection.
- Vehicle classification.
- Number plate detection and OCR.
- Local vehicle tracking.
- Cross-camera vehicle re-identification.
- Generation of structured vehicle snapshots.

### 2. Backend Module

Responsible for managing communication between the AI/ML system, database, and frontend.

Main responsibilities:
- AI snapshot ingestion.
- Camera management.
- Vehicle and detection data management.
- REST API development.
- WebSocket-based real-time updates.
- Database integration and validation.

### 3. Database Module

Responsible for persistent storage and retrieval of system information.

Main responsibilities:
- Camera information and locations.
- Vehicle identification records.
- Vehicle detection history.
- Tracking information.
- Historical analytics data.

### 4. Frontend Module

Responsible for presenting system information through an interactive dashboard.

Planned dashboard features:
- Overview dashboard.
- Live camera monitoring.
- Current vehicle counts.
- Vehicle search using registration number or global vehicle ID.
- Detection history.
- Camera location map.
- Traffic analytics.

## 📊 Expected Dashboard

The dashboard is designed to provide a centralized view of the traffic monitoring system, including:

- Total active cameras.
- Cameras online and offline.
- Vehicles currently visible.
- Recent vehicle detections.
- Vehicle category distribution.
- Camera locations on a map.
- Historical traffic activity.

## 🚀 Project Status

**Development in Progress**

The project is being developed through separate AI/ML, backend, database, and frontend modules. These components will be integrated into a unified intelligent traffic monitoring platform.

## 🔮 Future Scope

- Improved cross-camera vehicle re-identification.
- Traffic congestion detection and prediction.
- Advanced traffic pattern analysis.
- Integration with larger CCTV networks.
- Scalable cloud or edge deployment.
- Advanced analytics and automated reporting.

## 👥 Contributors

Developed collaboratively by the Traffic Sentinel project team.

This project is collaboratively developed by:

1. **Trishya Gupta**
2. **Amit Chauhan**
3. **Aditya Gupta**

## 📄 License

This project is distributed under the license provided in the repository's `LICENSE` file.
