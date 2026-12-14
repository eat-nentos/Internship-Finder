import re

# canonical -> aliases. Word-boundary matched against page text.
_VOCAB = {
    "python": ["python"],
    "java": ["java"],
    "javascript": ["javascript", "node.js", "nodejs", "node"],
    "typescript": ["typescript", "ts"],
    "c++": ["c++", "cpp"],
    "c#": ["c#", "csharp", ".net"],
    "go": ["golang", "go lang"],
    "rust": ["rust"],
    "kotlin": ["kotlin"],
    "swift": ["swift"],
    "ruby": ["ruby", "rails"],
    "php": ["php"],
    "scala": ["scala"],
    "r": ["r programming", "rstudio"],
    "sql": ["sql"],
    "bash": ["bash", "shell script"],
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    "react": ["react", "react.js", "reactjs"],
    "vue": ["vue", "vue.js", "vuejs"],
    "angular": ["angular"],
    "svelte": ["svelte"],
    "next.js": ["next.js", "nextjs"],
    "django": ["django"],
    "flask": ["flask"],
    "fastapi": ["fastapi"],
    "spring": ["spring boot", "spring"],
    "express": ["express.js", "expressjs"],
    "rest": ["rest api", "restful", "rest"],
    "graphql": ["graphql"],
    "grpc": ["grpc"],
    "websockets": ["websocket", "websockets"],
    "postgresql": ["postgresql", "postgres"],
    "mysql": ["mysql"],
    "sqlite": ["sqlite"],
    "mongodb": ["mongodb", "mongo"],
    "redis": ["redis"],
    "elasticsearch": ["elasticsearch", "elastic search"],
    "kafka": ["kafka"],
    "rabbitmq": ["rabbitmq"],
    "docker": ["docker", "containerization"],
    "kubernetes": ["kubernetes", "k8s"],
    "terraform": ["terraform"],
    "ansible": ["ansible"],
    "aws": ["aws", "amazon web services"],
    "gcp": ["gcp", "google cloud"],
    "azure": ["azure"],
    "linux": ["linux", "unix"],
    "git": ["git", "github", "gitlab"],
    "ci/cd": ["ci/cd", "cicd", "continuous integration"],
    "jenkins": ["jenkins"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning", "dl"],
    "nlp": ["nlp", "natural language processing"],
    "computer vision": ["computer vision", "cv"],
    "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch", "torch"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "matplotlib": ["matplotlib"],
    "seaborn": ["seaborn"],
    "opencv": ["opencv"],
    "huggingface": ["huggingface", "hugging face", "transformers"],
    "langchain": ["langchain"],
    "llm": ["llm", "large language model", "llms"],
    "data analysis": ["data analysis", "data analytics"],
    "data science": ["data science"],
    "data engineering": ["data engineering", "etl"],
    "statistics": ["statistics", "statistical"],
    "tableau": ["tableau"],
    "power bi": ["power bi", "powerbi"],
    "excel": ["excel", "spreadsheet"],
    "android": ["android"],
    "ios": ["ios"],
    "flutter": ["flutter"],
    "react native": ["react native"],
    "unity": ["unity"],
    "unreal": ["unreal"],
    "figma": ["figma"],
    "ui/ux": ["ui/ux", "ui design", "ux design", "user experience"],
    "product management": ["product management", "product manager"],
    "agile": ["agile", "scrum", "kanban"],
    "jira": ["jira"],
    "blockchain": ["blockchain", "web3", "solidity"],
    "cybersecurity": ["cybersecurity", "information security", "infosec"],
    "networking": ["networking", "tcp/ip"],
    "embedded": ["embedded", "microcontroller", "arduino", "raspberry pi"],
    "devops": ["devops"],
    "sre": ["sre", "site reliability"],
    "distributed systems": ["distributed systems", "distributed computing"],
    "operating systems": ["operating systems"],
    "compilers": ["compilers"],
    "algorithms": ["algorithms", "data structures"],
    "oop": ["oop", "object oriented", "object-oriented"],
    "testing": ["unit testing", "pytest", "jest", "selenium", "integration testing"],
    "microservices": ["microservices"],
    "api design": ["api design", "api development"],
    "tailwind": ["tailwind", "tailwindcss"],
    "bootstrap": ["bootstrap"],
    "sass": ["sass", "scss"],
}

_ALIAS_TO_CANON = {a.lower(): c for c, aliases in _VOCAB.items() for a in aliases}
_ALIAS_TO_CANON.update({c.lower(): c for c in _VOCAB})

# Pre-compile patterns once.
_PATTERNS = {canon: re.compile(r"\b" + r"\b|\b".join(map(re.escape, [canon] + aliases)) + r"\b", re.I)
             for canon, aliases in _VOCAB.items()}


def canonicalize(skill: str) -> str:
    return _ALIAS_TO_CANON.get(skill.lower().strip(), skill.lower().strip())


def find_skills(text: str) -> set[str]:
    if not text:
        return set()
    return {canon for canon, pat in _PATTERNS.items() if pat.search(text)}


def canonical_set(skills: list[str]) -> set[str]:
    return {canonicalize(s) for s in skills if s and s.strip()}