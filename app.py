from fastapi import FastAPI, HTTPException, Depends, status, Query
from pydantic import BaseModel, ConfigDict
from typing import Optional
from fastapi.security import HTTPBasic, HTTPBasicCredentials
import secrets
import math

from sqlalchemy import create_engine, Column, Integer, String, Boolean  # type: ignore[import-not-found]
from sqlalchemy.orm import Session, declarative_base, sessionmaker  # type: ignore[import-not-found]

DATABASE_URL = "sqlite:///./tarefas.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Tarefa(Base):
    __tablename__ = "tarefas"

    id = Column(Integer, primary_key=True, index=True)
    nome_tarefa = Column(String, index=True)
    descricao_tarefa = Column(String)
    tarefa_concluida = Column(Boolean, default=False)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class TarefaCreate(BaseModel):
    nome_tarefa: str
    descricao_tarefa: str
    tarefa_concluida: bool = False

class TarefaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome_tarefa: str
    descricao_tarefa: str
    tarefa_concluida: bool

app = FastAPI()
security = HTTPBasic()

def verificar_usuario(credentials: HTTPBasicCredentials = Depends(security)):
    usuario_valido = secrets.compare_digest(credentials.username, "admin")
    senha_valida = secrets.compare_digest(credentials.password, "admin")
    
    if not (usuario_valido and senha_valida):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

@app.post("/tarefas")
def post_tarefas(
    tarefa: TarefaCreate,
    db: Session = Depends(get_db),
    usuario: str = Depends(verificar_usuario)
):
    nova_tarefa = Tarefa(
        nome_tarefa=tarefa.nome_tarefa,
        descricao_tarefa=tarefa.descricao_tarefa,
        tarefa_concluida=tarefa.tarefa_concluida,
    )
    db.add(nova_tarefa)
    db.commit()
    db.refresh(nova_tarefa)
    return {
        "message": "Tarefa adicionada com sucesso!",
        "id": nova_tarefa.id,
        "tarefa": TarefaResponse.model_validate(nova_tarefa),
    }

@app.get("/tarefas")
def get_tarefas(
    page: int = Query(default=1, ge=1, description="Número da página"),
    size: int = Query(default=10, ge=1, le=100, description="Quantidade de tarefas por página"),
    limit: Optional[int] = Query(default=None, ge=1, le=100, description="Alias para size"),
    order_by: Optional[str] = Query(default=None, description="Campo para ordenação ('nome', 'descricao', 'id')"),
    db: Session = Depends(get_db),
    usuario: str = Depends(verificar_usuario)
):
    query = db.query(Tarefa)

    if order_by:
        campo = order_by.lower()
        if campo in ("nome", "nome_tarefa"):
            query = query.order_by(Tarefa.nome_tarefa.asc())
        elif campo in ("descricao", "descricao_tarefa"):
            query = query.order_by(Tarefa.descricao_tarefa.asc())
        elif campo == "id":
            query = query.order_by(Tarefa.id.asc())
        elif campo in ("concluida", "tarefa_concluida", "status"):
            query = query.order_by(Tarefa.tarefa_concluida.asc())
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Campo de ordenação '{order_by}' inválido. Escolha entre: 'nome', 'descricao' ou 'id'."
            )

    total_tarefas = query.count()
    limite = limit if limit is not None else size
    total_paginas = math.ceil(total_tarefas / limite) if total_tarefas > 0 else 1
    start = (page - 1) * limite
    tarefas_paginadas = query.offset(start).limit(limite).all()

    return {
        "pagina_atual": page,
        "itens_por_pagina": limite,
        "total_tarefas": total_tarefas,
        "total_paginas": total_paginas,
        "Lista de tarefas": [TarefaResponse.model_validate(t) for t in tarefas_paginadas],
    }

@app.put("/tarefas/{nome_tarefa}")
@app.put("/tarefas")
def put_tarefas(
    nome_tarefa: str,
    db: Session = Depends(get_db),
    usuario: str = Depends(verificar_usuario)
):
    tarefa_db = db.query(Tarefa).filter(Tarefa.nome_tarefa == nome_tarefa).first()
    if not tarefa_db:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada na lista")
    tarefa_db.tarefa_concluida = True
    db.commit()
    db.refresh(tarefa_db)
    return {"message": "Tarefa atualizada com sucesso!", "tarefa": TarefaResponse.model_validate(tarefa_db)}

@app.delete("/tarefas/{nome_tarefa}")
@app.delete("/tarefas")
def delete_tarefas(
    nome_tarefa: str,
    db: Session = Depends(get_db),
    usuario: str = Depends(verificar_usuario)
):
    tarefa_db = db.query(Tarefa).filter(Tarefa.nome_tarefa == nome_tarefa).first()
    if not tarefa_db:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada na lista")
    db.delete(tarefa_db)
    db.commit()
    return {"message": "Tarefa removida com sucesso!"}
