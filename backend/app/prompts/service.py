from sqlalchemy.orm import Session
from backend.app.database.models import PromptTemplate, PromptVersion

class PromptService:
    def __init__(self, db: Session):
        self.db = db

    def create_prompt(self, team_id: str, name: str, description: str | None = None) -> PromptTemplate:
        template = PromptTemplate(team_id=team_id, name=name, description=description)
        self.db.add(template)
        self.db.commit()
        return template

    def create_version(self, prompt_id: int, template_text: str, variables: list[str] | None = None) -> PromptVersion:
        # Get latest version number
        last_version = self.db.query(PromptVersion).filter(
            PromptVersion.prompt_id == prompt_id
        ).order_by(PromptVersion.version_number.desc()).first()

        new_version_number = (last_version.version_number + 1) if last_version else 1

        version = PromptVersion(
            prompt_id=prompt_id,
            version_number=new_version_number,
            template_text=template_text,
            variables_json=str(variables or [])
        )
        self.db.add(version)
        self.db.commit()
        return version

    def get_active_prompt(self, prompt_id: int) -> PromptVersion | None:
        template = self.db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
        if not template or not template.active_version_id:
            return None
        return self.db.query(PromptVersion).filter(PromptVersion.id == template.active_version_id).first()
