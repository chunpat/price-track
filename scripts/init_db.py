from sqlmodel import Session, create_engine, select
from pricetrack.models import Platform, SQLModel
from pricetrack.settings import settings

def init_db():
    engine = create_engine(settings.database_url)
    SQLModel.metadata.create_all(engine)
    
    with Session(engine) as session:
        # Check if Dongchedi exists
        statement = select(Platform).where(Platform.code == "dongchedi")
        platform = session.exec(statement).first()
        
        if not platform:
            platform = Platform(
                code="dongchedi",
                name="懂车帝",
                base_url="https://www.dongchedi.com"
            )
            session.add(platform)
            print("Added Dongchedi platform.")
        
        # Check if Guazi exists (for completeness)
        statement = select(Platform).where(Platform.code == "guazi")
        guazi = session.exec(statement).first()
        if not guazi:
            guazi = Platform(
                code="guazi",
                name="瓜子二手车",
                base_url="https://www.guazi.com"
            )
            session.add(guazi)
            print("Added Guazi platform.")
            
        session.commit()

if __name__ == "__main__":
    init_db()
