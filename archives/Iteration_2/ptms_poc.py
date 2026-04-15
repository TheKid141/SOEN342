import csv
import sys
from datetime import datetime

# ==========================================
# Domain Classes
# ==========================================

class Collaborator:
    LIMITS = {
        "JUNIOR": 10,
        "INTERMEDIATE": 5,
        "SENIOR": 2
    }

    def __init__(self, name, category="JUNIOR"):
        self.name = name
        self.category = category.upper() if category.upper() in self.LIMITS else "JUNIOR"
        self.open_tasks_count = 0

    def can_accept_task(self):
        return self.open_tasks_count < self.LIMITS.get(self.category, 0)

    def assign_task(self):
        if not self.can_accept_task():
            raise ValueError(f"Collaborator {self.name} ({self.category}) reached limit of {self.LIMITS[self.category]} open tasks.")
        self.open_tasks_count += 1

class Project:
    def __init__(self, name, description=""):
        self.name = name
        self.description = description
        self.collaborators = {}  # name -> Collaborator

    def get_or_create_collaborator(self, name, category="JUNIOR"):
        if name not in self.collaborators:
            self.collaborators[name] = Collaborator(name, category)
        return self.collaborators[name]

class Subtask:
    def __init__(self, title, assignee=None, status="OPEN"):
        self.title = title
        self.status = status
        self.assignee = assignee

class Task:
    def __init__(self, title, description="", status="OPEN", priority="MEDIUM", due_date="", project=None):
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.due_date = due_date
        self.project = project
        self.subtasks = []

    def matches(self, criteria):
        """Checks if task matches given search criteria dictionary."""
        if not criteria:
            return True
        if "status" in criteria and criteria["status"].lower() != self.status.lower():
            return False
        if "keyword" in criteria:
            kw = criteria["keyword"].lower()
            if kw not in self.title.lower() and kw not in self.description.lower():
                return False
        if "priority" in criteria and criteria["priority"].lower() != self.priority.lower():
            return False
        return True

# ==========================================
# Controller / System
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

    def import_csv(self, file_path):
        """Imports tasks from a CSV file, auto-creating projects and collaborators."""
        try:
            with open(file_path, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    # 1. Handle Project
                    proj_name = row.get("ProjectName", "").strip()
                    proj_desc = row.get("Project Description", "").strip()
                    project = self.get_or_create_project(proj_name, proj_desc)

                    # 2. Handle Task
                    task = Task(
                        title=row.get("TaskName", "Untitled"),
                        description=row.get("Description", ""),
                        status=row.get("Status", "OPEN").upper() or "OPEN",
                        priority=row.get("Priority", "MEDIUM").upper() or "MEDIUM",
                        due_date=row.get("DueDate", ""),
                        project=project
                    )

                    # 3. Handle Subtask & Collaborator
                    collab_name = row.get("Collaborator", "").strip()
                    collab_cat = row.get("CollaboratorCategory", "JUNIOR").strip()
                    subtask_title = row.get("Subtask", "").strip()

                    if collab_name and project:
                        collab = project.get_or_create_collaborator(collab_name, collab_cat)
                        try:
                            if task.status == "OPEN":
                                collab.assign_task() # May raise error if limit reached
                            if not subtask_title:
                                subtask_title = f"Task assignment for {collab_name}"
                            task.subtasks.append(Subtask(subtask_title, assignee=collab))
                        except ValueError as e:
                            print(f"[WARNING] Skipping assignment for row: {e}")
                            
                    elif subtask_title:
                        task.subtasks.append(Subtask(subtask_title))

                    self.tasks.append(task)
                    count += 1
            print(f"[SUCCESS] Imported {count} tasks from {file_path}")
        except FileNotFoundError:
            print(f"[ERROR] File not found: {file_path}")
        except Exception as e:
            print(f"[ERROR] Failed to import CSV: {e}")

    def export_csv(self, file_path):
        """Exports all database tasks into a CSV."""
        fieldnames = [
            "TaskName", "Description", "Subtask", "Status", "Priority", 
            "DueDate", "ProjectName", "Project Description", 
            "Collaborator", "CollaboratorCategory"
        ]
        try:
            with open(file_path, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for t in self.tasks:
                    # A task might have multiple subtasks, handle first or flattening. 
                    # For POC, exporting main task + first subtask info if exists.
                    sub_title, col_name, col_cat = "", "", ""
                    if t.subtasks:
                        st = t.subtasks[0]
                        sub_title = st.title
                        if st.assignee:
                            col_name = st.assignee.name
                            col_cat = st.assignee.category

                    writer.writerow({
                        "TaskName": t.title,
                        "Description": t.description,
                        "Subtask": sub_title,
                        "Status": t.status,
                        "Priority": t.priority,
                        "DueDate": t.due_date,
                        "ProjectName": t.project.name if t.project else "",
                        "Project Description": t.project.description if t.project else "",
                        "Collaborator": col_name,
                        "CollaboratorCategory": col_cat
                    })
            print(f"[SUCCESS] Database exported to {file_path}")
        except Exception as e:
            print(f"[ERROR] Failed to export CSV: {e}")

    def search_and_view(self, criteria=None):
        """Searches tasks based on criteria. If None, sorts OPEN by due date."""
        if not criteria:
            results = [t for t in self.tasks if t.status == "OPEN"]
            results.sort(key=lambda x: x.due_date or "9999-99-99") # Fallback for no date
        else:
            results = [t for t in self.tasks if t.matches(criteria)]
            
        print(f"\n--- Search Results ({len(results)} found) ---")
        for i, t in enumerate(results, 1):
            proj = f" [{t.project.name}]" if t.project else ""
            print(f"{i}. {t.title}{proj} | Status: {t.status} | Priority: {t.priority} | Due: {t.due_date}")
            for st in t.subtasks:
                assignee = f" (Assigned to: {st.assignee.name})" if st.assignee else ""
                print(f"   └─ Subtask: {st.title}{assignee}")
        print("--------------------------------------\n")


# ==========================================
# Simple CLI UI for PoC
# ==========================================
def main():
    ptms = PTMSController()
    print("Welcome to PTMS (Proof of Concept - Iteration II)")
    
    while True:
        print("1. Import from CSV")
        print("2. Export to CSV")
        print("3. View All Open Tasks (Sorted)")
        print("4. Search Tasks by Keyword")
        print("5. Exit")
        choice = input("Select an option: ")

        if choice == '1':
            file_path = input("Enter CSV file path (e.g., tasks.csv): ")
            ptms.import_csv(file_path)
        elif choice == '2':
            file_path = input("Enter destination CSV file path: ")
            ptms.export_csv(file_path)
        elif choice == '3':
            ptms.search_and_view(None)
        elif choice == '4':
            kw = input("Enter keyword (title/description): ")
            ptms.search_and_view({"keyword": kw})
        elif choice == '5':
            print("Exiting PTMS. Goodbye!")
            sys.exit(0)
        else:
            print("Invalid option. Please try again.\n")

if __name__ == "__main__":
    main()