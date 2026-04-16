import json
import sys
import uuid


# ==========================================
# Domain Layer
# ==========================================


class Collaborator:
    LIMITS = {"JUNIOR": 10, "INTERMEDIATE": 5, "SENIOR": 2}

    def __init__(self, name, category="JUNIOR", open_tasks_count=0):
        self.name = name
        self.category = category.upper() if category.upper() in self.LIMITS else "JUNIOR"
        self.open_tasks_count = open_tasks_count

    def is_overloaded(self):
        return self.open_tasks_count >= self.LIMITS.get(self.category, 0)

    def can_accept_task(self):
        return not self.is_overloaded()

    def assign_task(self):
        if not self.can_accept_task():
            raise ValueError(
                f"Collaborator {self.name} reached limit of {self.LIMITS[self.category]} tasks."
            )
        self.open_tasks_count += 1

    def to_dict(self):
        return {
            "name": self.name,
            "category": self.category,
            "open_tasks_count": self.open_tasks_count,
        }


class Project:
    def __init__(self, name, description=""):
        self.name = name
        self.description = description
        self.collaborators = {}

    def add_collaborator(self, collaborator):
        self.collaborators[collaborator.name] = collaborator

    def get_collaborator(self, name):
        return self.collaborators.get(name)

    def to_dict(self):
        return {
            "name": self.name,
            "description": self.description,
            "collaborators": {k: v.to_dict() for k, v in self.collaborators.items()},
        }


class Subtask:
    def __init__(self, title, assignee=None, is_completed=False):
        self.title = title
        self.is_completed = is_completed
        self.assignee = assignee

    def to_dict(self):
        return {
            "title": self.title,
            "is_completed": self.is_completed,
            "assignee_name": self.assignee.name if self.assignee else None,
        }


class Task:
    def __init__(
        self,
        title,
        description="",
        status="OPEN",
        priority="MEDIUM",
        due_date="",
        project=None,
    ):
        self.id = str(uuid.uuid4())
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.due_date = due_date
        self.project = project
        self.subtasks = []

    def matches(self, criteria):
        if not criteria:
            return True
        if "status" in criteria and criteria["status"].lower() != self.status.lower():
            return False
        if "priority" in criteria and criteria["priority"].lower() != self.priority.lower():
            return False
        return True

    def get_subtasks_summary(self):
        completed = len([subtask for subtask in self.subtasks if subtask.is_completed])
        return f"{completed}/{len(self.subtasks)} Subtasks Completed"

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "due_date": self.due_date,
            "project_name": self.project.name if self.project else None,
            "subtasks": [subtask.to_dict() for subtask in self.subtasks],
        }


# ==========================================
# Infrastructure Layer
# ==========================================


class ICalGateway:
    def export_tasks(self, tasks, file_path):
        raise NotImplementedError


class BasicICalAdapter(ICalGateway):
    def export_tasks(self, tasks, file_path):
        try:
            with open(file_path, "w", encoding="utf-8") as file:
                file.write("BEGIN:VCALENDAR\nVERSION:2.0\n")
                for task in tasks:
                    if task.due_date:
                        file.write("BEGIN:VEVENT\n")
                        file.write(f"SUMMARY:{task.title}\n")
                        file.write(f"DESCRIPTION:{task.description}\n")
                        date_str = task.due_date.replace("-", "")
                        file.write(f"DTSTART;VALUE=DATE:{date_str}\n")
                        file.write("END:VEVENT\n")
                file.write("END:VCALENDAR\n")
            return True
        except OSError:
            return False


# ==========================================
# Application / Controller Layer
# ==========================================


class PTMSController:
    def __init__(self):
        self.tasks = []
        self.projects = {}

    def get_or_create_project(self, name, desc=""):
        if not name:
            return None
        if name not in self.projects:
            self.projects[name] = Project(name, desc)
        return self.projects[name]

    def save_data(self):
        """Document-style storage implementation using JSON."""
        data = {
            "projects": [project.to_dict() for project in self.projects.values()],
            "tasks": [task.to_dict() for task in self.tasks],
        }
        with open("ptms_data.json", "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
        print("[SUCCESS] State persisted to ptms_data.json")

    def load_data(self):
        try:
            with open("ptms_data.json", "r", encoding="utf-8") as file:
                data = json.load(file)
                for project_data in data.get("projects", []):
                    project = self.get_or_create_project(
                        project_data["name"], project_data["description"]
                    )
                    for collaborator_name, collaborator_data in project_data.get(
                        "collaborators", {}
                    ).items():
                        project.add_collaborator(
                            Collaborator(
                                collaborator_name,
                                collaborator_data["category"],
                                collaborator_data["open_tasks_count"],
                            )
                        )

                for task_data in data.get("tasks", []):
                    project = self.projects.get(task_data["project_name"])
                    task = Task(
                        task_data["title"],
                        task_data["description"],
                        task_data["status"],
                        task_data["priority"],
                        task_data["due_date"],
                        project,
                    )
                    task.id = task_data["id"]
                    for subtask_data in task_data.get("subtasks", []):
                        assignee = (
                            project.get_collaborator(subtask_data["assignee_name"])
                            if project and subtask_data["assignee_name"]
                            else None
                        )
                        task.subtasks.append(
                            Subtask(
                                subtask_data["title"],
                                assignee,
                                subtask_data["is_completed"],
                            )
                        )
                    self.tasks.append(task)
            print("[SUCCESS] Data loaded from ptms_data.json")
        except FileNotFoundError:
            print("[INFO] No existing database found. Starting fresh.")

    def export_to_ical(self, criteria=None):
        tasks_to_export = [task for task in self.tasks if task.matches(criteria)]
        adapter = BasicICalAdapter()
        success = adapter.export_tasks(tasks_to_export, "tasks_export.ics")
        if success:
            print("[SUCCESS] Tasks exported to tasks_export.ics")
        else:
            print("[ERROR] Failed to export iCal.")

    def view_overloaded_collaborators(self):
        print("\n--- Overloaded Collaborators ---")
        found = False
        for project in self.projects.values():
            for collaborator in project.collaborators.values():
                if collaborator.is_overloaded():
                    print(
                        f"Project: {project.name} | Collaborator: {collaborator.name} "
                        f"({collaborator.category}) - {collaborator.open_tasks_count} tasks"
                    )
                    found = True
        if not found:
            print("No collaborators are currently overloaded.")


# ==========================================
# Presentation Layer
# ==========================================


def main():
    ptms = PTMSController()
    ptms.load_data()

    while True:
        print("\n--- PTMS Iteration IV ---")
        print("1. Save Data (JSON Persistence)")
        print("2. Export Open Tasks to iCal")
        print("3. View Overloaded Collaborators")
        print("4. Exit")
        choice = input("Select an option: ")

        if choice == "1":
            ptms.save_data()
        elif choice == "2":
            ptms.export_to_ical({"status": "OPEN"})
        elif choice == "3":
            ptms.view_overloaded_collaborators()
        elif choice == "4":
            ptms.save_data()
            print("Exiting...")
            sys.exit(0)


if __name__ == "__main__":
    main()
