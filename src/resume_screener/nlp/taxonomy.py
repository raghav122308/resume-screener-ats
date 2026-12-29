"""Canonical technical and domain skill taxonomy with alias normalization."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    """Canonical skill entry with category and synonym aliases."""

    name: str
    category: str
    aliases: tuple[str, ...] = ()
    case_sensitive: bool = False


SKILL_TAXONOMY: tuple[SkillDefinition, ...] = (
    # Programming Languages
    SkillDefinition("Python", "Programming", ("python3", "py")),
    SkillDefinition("SQL", "Databases & SQL", ("structured query language",)),
    SkillDefinition("JavaScript", "Programming", ("js", "ecmascript")),
    SkillDefinition("TypeScript", "Programming", ("ts",)),
    SkillDefinition("Java", "Programming", ()),
    SkillDefinition("C++", "Programming", ("cpp",)),
    SkillDefinition("C#", "Programming", ("csharp", ".net")),
    SkillDefinition("Go", "Programming", ("golang",), case_sensitive=True),
    SkillDefinition("Rust", "Programming", ()),
    SkillDefinition("R", "Programming", ("r language",), case_sensitive=True),
    SkillDefinition("Scala", "Programming", ()),
    SkillDefinition("Bash", "Programming", ("shell scripting", "shell")),
    SkillDefinition("HTML", "Web & APIs", ("html5",)),
    SkillDefinition("CSS", "Web & APIs", ("css3", "tailwind", "tailwindcss")),
    # NLP & AI
    SkillDefinition(
        "Natural Language Processing",
        "NLP & AI",
        ("nlp", "text mining", "text analytics"),
    ),
    SkillDefinition("Machine Learning", "NLP & AI", ("ml",)),
    SkillDefinition("Deep Learning", "NLP & AI", ("neural networks",)),
    SkillDefinition(
        "Sentence Transformers",
        "NLP & AI",
        ("sentence-transformers", "sbert", "bi-encoder"),
    ),
    SkillDefinition("spaCy", "NLP & AI", ("spacy",)),
    SkillDefinition("NLTK", "NLP & AI", ("nltk",)),
    SkillDefinition(
        "Hugging Face",
        "NLP & AI",
        ("huggingface", "hf transformers"),
    ),
    SkillDefinition("Transformers", "NLP & AI", ("bert", "roberta", "deberta")),
    SkillDefinition("PyTorch", "NLP & AI", ("torch",)),
    SkillDefinition("TensorFlow", "NLP & AI", ("keras",)),
    SkillDefinition("scikit-learn", "NLP & AI", ("sklearn", "scikit learn")),
    SkillDefinition("XGBoost", "NLP & AI", ("xgboost",)),
    SkillDefinition("LightGBM", "NLP & AI", ("lightgbm",)),
    SkillDefinition("Embeddings", "NLP & AI", ("vector embeddings", "word2vec", "dense retrieval")),
    SkillDefinition("Semantic Search", "NLP & AI", ("vector search", "dense search")),
    SkillDefinition("Information Retrieval", "NLP & AI", ("hybrid search", "ranking")),
    SkillDefinition("BM25", "NLP & AI", ("bm25okapi", "okapi bm25")),
    SkillDefinition("TF-IDF", "NLP & AI", ("tfidf", "tf idf")),
    SkillDefinition("Text Similarity", "NLP & AI", ("cosine similarity", "semantic similarity")),
    SkillDefinition("Named Entity Recognition", "NLP & AI", ("ner",)),
    SkillDefinition("Sentiment Analysis", "NLP & AI", ("opinion mining",)),
    SkillDefinition(
        "Large Language Models",
        "NLP & AI",
        ("llm", "llms", "generative ai", "genai"),
    ),
    SkillDefinition("RAG", "NLP & AI", ("retrieval-augmented generation", "retrieval augmented")),
    SkillDefinition("LangChain", "NLP & AI", ("langchain",)),
    SkillDefinition("Prompt Engineering", "NLP & AI", ("prompt design",)),
    SkillDefinition("FAISS", "NLP & AI", ("faiss",)),
    SkillDefinition("Qdrant", "NLP & AI", ("qdrant",)),
    SkillDefinition("Milvus", "NLP & AI", ("milvus",)),
    SkillDefinition("ChromaDB", "NLP & AI", ("chroma", "chromadb")),
    SkillDefinition("Pinecone", "NLP & AI", ("pinecone",)),
    SkillDefinition("OpenAI API", "NLP & AI", ("openai", "gpt-4")),
    SkillDefinition("ONNX", "NLP & AI", ("onnxruntime",)),
    # Data Science & Engineering
    SkillDefinition("pandas", "Data Engineering", ("pandas",)),
    SkillDefinition("NumPy", "Data Engineering", ("numpy",)),
    SkillDefinition("SciPy", "Data Engineering", ("scipy",)),
    SkillDefinition("Polars", "Data Engineering", ("polars",)),
    SkillDefinition(
        "ETL/ELT",
        "Data Engineering",
        ("etl", "elt", "data pipeline", "data pipelines"),
    ),
    SkillDefinition("Dimensional Modeling", "Data Engineering", ("star schema", "data modeling")),
    SkillDefinition("Data Quality", "Data Engineering", ("data validation", "great expectations")),
    SkillDefinition("dbt", "Data Engineering", ("data build tool",)),
    SkillDefinition("Apache Airflow", "Data Engineering", ("airflow",)),
    SkillDefinition("PySpark", "Data Engineering", ("pyspark", "apache spark", "spark")),
    SkillDefinition("Kafka", "Data Engineering", ("apache kafka", "event streaming")),
    SkillDefinition("SQLFluff", "Data Engineering", ("sqlfluff",)),
    SkillDefinition("Matplotlib", "Data Engineering", ("matplotlib",)),
    SkillDefinition("Plotly", "Data Engineering", ("plotly",)),
    SkillDefinition("Tableau", "Data Engineering", ("tableau",)),
    SkillDefinition("Power BI", "Data Engineering", ("powerbi", "power bi")),
    SkillDefinition("Streamlit", "Data Engineering", ("streamlit",)),
    SkillDefinition("A/B Testing", "Data Engineering", ("ab testing", "experimentation")),
    SkillDefinition("Statistics", "Data Engineering", ("statistical analysis", "probability")),
    # Databases & Warehouses
    SkillDefinition("PostgreSQL", "Databases & SQL", ("postgres", "psql")),
    SkillDefinition("MySQL", "Databases & SQL", ("mysql",)),
    SkillDefinition("SQLite", "Databases & SQL", ("sqlite3",)),
    SkillDefinition("MongoDB", "Databases & SQL", ("mongo",)),
    SkillDefinition("Redis", "Databases & SQL", ("redis",)),
    SkillDefinition("Elasticsearch", "Databases & SQL", ("elastic search", "opensearch")),
    SkillDefinition("Snowflake", "Databases & SQL", ("snowflake",)),
    SkillDefinition("BigQuery", "Databases & SQL", ("google bigquery",)),
    SkillDefinition("Redshift", "Databases & SQL", ("amazon redshift",)),
    SkillDefinition("ClickHouse", "Databases & SQL", ("clickhouse",)),
    SkillDefinition("DuckDB", "Databases & SQL", ("duckdb",)),
    SkillDefinition("SQLAlchemy", "Databases & SQL", ("sqlalchemy",)),
    # Web & APIs
    SkillDefinition("FastAPI", "Web & APIs", ("fastapi",)),
    SkillDefinition("Django", "Web & APIs", ("django",)),
    SkillDefinition("Flask", "Web & APIs", ("flask",)),
    SkillDefinition("REST API", "Web & APIs", ("rest apis", "restful", "restful api")),
    SkillDefinition("GraphQL", "Web & APIs", ("graphql",)),
    SkillDefinition("React", "Web & APIs", ("reactjs", "react.js")),
    SkillDefinition("Next.js", "Web & APIs", ("nextjs",)),
    SkillDefinition("Node.js", "Web & APIs", ("nodejs",)),
    SkillDefinition("Express", "Web & APIs", ("expressjs", "express.js")),
    SkillDefinition("gRPC", "Web & APIs", ("grpc",)),
    SkillDefinition("WebSockets", "Web & APIs", ("websocket",)),
    SkillDefinition("OAuth", "Web & APIs", ("oauth2", "oidc", "jwt")),
    SkillDefinition("Pydantic", "Web & APIs", ("pydantic",)),
    # MLOps & Cloud
    SkillDefinition("Docker", "MLOps & Cloud", ("dockerfile", "containerization")),
    SkillDefinition("Kubernetes", "MLOps & Cloud", ("k8s", "eks", "gke")),
    SkillDefinition("AWS", "MLOps & Cloud", ("amazon web services", "s3", "ec2", "lambda")),
    SkillDefinition("GCP", "MLOps & Cloud", ("google cloud", "google cloud platform")),
    SkillDefinition("Azure", "MLOps & Cloud", ("microsoft azure",)),
    SkillDefinition("Terraform", "MLOps & Cloud", ("iac",)),
    SkillDefinition("MLflow", "MLOps & Cloud", ("mlflow",)),
    SkillDefinition("Weights & Biases", "MLOps & Cloud", ("wandb",)),
    SkillDefinition("Airflow", "MLOps & Cloud", ()),
    SkillDefinition("Prometheus", "MLOps & Cloud", ("prometheus",)),
    SkillDefinition("Grafana", "MLOps & Cloud", ("grafana",)),
    SkillDefinition("OpenTelemetry", "MLOps & Cloud", ("opentelemetry", "otel")),
    SkillDefinition("Linux", "MLOps & Cloud", ("ubuntu", "debian", "unix")),
    SkillDefinition("Nginx", "MLOps & Cloud", ("nginx",)),
    SkillDefinition("Ray", "MLOps & Cloud", ("ray serve",)),
    SkillDefinition("Triton", "MLOps & Cloud", ("triton inference server",)),
    # Testing, DevOps & Quality
    SkillDefinition("Git", "Testing & Quality", ("git version control",)),
    SkillDefinition("GitHub Actions", "Testing & Quality", ("gh actions",)),
    SkillDefinition("CI/CD", "Testing & Quality", ("cicd", "continuous integration", "devops")),
    SkillDefinition("pytest", "Testing & Quality", ("unit testing", "integration testing")),
    SkillDefinition("Playwright", "Testing & Quality", ("playwright",)),
    SkillDefinition("Selenium", "Testing & Quality", ("selenium",)),
    SkillDefinition("Ruff", "Testing & Quality", ("flake8", "black", "isort")),
    SkillDefinition("mypy", "Testing & Quality", ("type checking",)),
    SkillDefinition(
        "Security Scanning",
        "Testing & Quality",
        ("bandit", "sast", "codeql", "owasp"),
    ),
    SkillDefinition("Docker Compose", "Testing & Quality", ("docker-compose",)),
    SkillDefinition("Jira", "Testing & Quality", ("agile", "scrum")),
    SkillDefinition("System Design", "Testing & Quality", ("distributed systems", "microservices")),
    SkillDefinition("Technical Writing", "Testing & Quality", ("documentation", "api docs")),
)


def build_category_map() -> dict[str, str]:
    """Return mapping of canonical skill name to taxonomy category."""
    return {entry.name: entry.category for entry in SKILL_TAXONOMY}


def find_canonical_skill(raw_skill: str) -> tuple[str, str]:
    """Map an arbitrary user-entered skill label to canonical name and category."""
    cleaned = raw_skill.strip()
    lowered = cleaned.lower()
    for entry in SKILL_TAXONOMY:
        if lowered == entry.name.lower() or lowered in {alias.lower() for alias in entry.aliases}:
            return entry.name, entry.category
    return cleaned, "Custom"
