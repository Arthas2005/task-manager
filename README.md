# Task Manager

A simple web-based task management system built with Python, Flask, HTML, CSS, and SQLite.

## About the Project

Task Manager is a web application designed to help users organize their tasks, manage projects, and track work progress in one place.

The system provides a simple environment for creating boards, managing tasks, assigning responsibilities, and monitoring task status.

## Technologies Used

- Python
- Flask
- SQLite
- HTML
- CSS
- Jinja2 Templates

## Main Features

- User registration and login
- Create and manage boards
- Create and manage tasks
- Assign tasks to users
- Set task deadlines
- Update task status
- Store application data using SQLite

## Project Structure

```text
taskmanager-flask/
├── app.py
├── passenger_wsgi.py
├── requirements.txt
├── templates/
├── static/
└── instance/
```

## Installation and Setup

1. Clone the repository:

```bash
git clone https://github.com/USERNAME/task-manager.git
```

2. Enter the project directory:

```bash
cd task-manager
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Run the application:

```bash
python app.py
```

5. Open the application in your browser using the local address displayed by Flask.

## Database

The project uses SQLite for storing application data. The database is initialized automatically by the application.

## Deployment

The application is deployed on a shared hosting environment using cPanel and Python Application Setup.

## Project Status

This project was developed as an academic software engineering project.

## License

This project is intended for educational purposes.
