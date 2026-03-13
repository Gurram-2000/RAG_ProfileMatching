"""
Resume RAG System - Document Processing and Vector Database Management
Implements document chunking, embedding generation, and vector storage
"""

import os
import json
import re
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import PyPDF2
import chromadb
from chromadb.config import Settings
import numpy as np
from dataclasses import dataclass, asdict
from datetime import datetime
import hashlib


@dataclass
class ResumeMetadata:
    """Metadata extracted from resume"""
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: List[str] = None
    experience_years: int = 0
    education: List[str] = None
    certifications: List[str] = None
    file_path: str = ""
    content_hash: str = ""
    processed_at: str = ""
    
    def __post_init__(self):
        if self.skills is None:
            self.skills = []
        if self.education is None:
            self.education = []
        if self.certifications is None:
            self.certifications = []
        if not self.processed_at:
            self.processed_at = datetime.now().isoformat()


class ResumeChunker:
    """Intelligent document chunking with section preservation"""
    
    # Section patterns for resume parsing
    SECTION_PATTERNS = {
        'education': r'(?:education|academic|qualification)',
        'experience': r'(?:experience|work|employment|professional)',
        'skills': r'(?:skill|competency|technical)',
        'certification': r'(?:certification|license|award)',
        'summary': r'(?:summary|objective|profile|about)',
    }
    
    def __init__(self, chunk_size: int = 500, overlap: int = 100):
        """
        Initialize chunker
        
        Args:
            chunk_size: Characters per chunk
            overlap: Overlap between consecutive chunks
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def chunk_resume(self, text: str, metadata: Dict) -> List[Tuple[str, Dict]]:
        """
        Chunk resume while preserving section structure
        
        Args:
            text: Resume content
            metadata: Resume metadata
            
        Returns:
            List of (chunk_text, chunk_metadata) tuples
        """
        chunks = []
        
        # Try to split by major sections
        sections = self._identify_sections(text)
        
        if sections:
            for section_name, section_text in sections:
                section_chunks = self._chunk_text(section_text)
                for i, chunk in enumerate(section_chunks):
                    chunk_metadata = metadata.copy()
                    chunk_metadata['section'] = section_name
                    chunk_metadata['chunk_index'] = i
                    chunk_metadata['chunk_count'] = len(section_chunks)
                    chunks.append((chunk, chunk_metadata))
        else:
            # Fallback to simple chunking if no sections found
            simple_chunks = self._chunk_text(text)
            for i, chunk in enumerate(simple_chunks):
                chunk_metadata = metadata.copy()
                chunk_metadata['section'] = 'general'
                chunk_metadata['chunk_index'] = i
                chunk_metadata['chunk_count'] = len(simple_chunks)
                chunks.append((chunk, chunk_metadata))
        
        return chunks
    
    def _identify_sections(self, text: str) -> List[Tuple[str, str]]:
        """Identify major sections in resume"""
        sections = []
        current_section = None
        section_start = 0
        
        lines = text.split('\n')
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            
            # Check if this line is a section header
            for section_key, pattern in self.SECTION_PATTERNS.items():
                if re.match(pattern, line_lower) and len(line_lower) < 50:
                    # Save previous section
                    if current_section:
                        section_text = '\n'.join(lines[section_start:i]).strip()
                        if section_text:
                            sections.append((current_section, section_text))
                    
                    current_section = section_key
                    section_start = i + 1
                    break
        
        # Add last section
        if current_section:
            section_text = '\n'.join(lines[section_start:]).strip()
            if section_text:
                sections.append((current_section, section_text))
        
        return sections
    
    def _chunk_text(self, text: str) -> List[str]:
        """Simple overlapping chunking"""
        chunks = []
        words = text.split()
        current_chunk = []
        current_size = 0
        
        for word in words:
            current_chunk.append(word)
            current_size += len(word) + 1
            
            if current_size >= self.chunk_size:
                chunks.append(' '.join(current_chunk))
                # Create overlap
                overlap_count = max(1, len(current_chunk) // 3)
                current_chunk = current_chunk[-overlap_count:]
                current_size = sum(len(w) for w in current_chunk) + overlap_count
        
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks


class MetadataExtractor:
    """Extract key metadata from resume text"""
    
    # Common skills dictionary
    COMMON_SKILLS = {
        'programming': ['python', 'java', 'javascript', 'cpp', 'csharp', 'go', 'rust', 'kotlin'],
        'web': ['react', 'angular', 'vue', 'html', 'css', 'nodejs', 'django', 'flask'],
        'data': ['sql', 'nosql', 'hadoop', 'spark', 'tensorflow', 'pytorch', 'scikit-learn'],
        'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform'],
        'tools': ['git', 'jira', 'jenkins', 'gitlab', 'github', 'bitbucket'],
    }
    
    def extract_metadata(self, text: str, file_path: str) -> ResumeMetadata:
        """Extract structured metadata from resume text"""
        
        metadata = ResumeMetadata(
            name=self._extract_name(text),
            email=self._extract_email(text),
            phone=self._extract_phone(text),
            skills=self._extract_skills(text),
            experience_years=self._extract_experience_years(text),
            education=self._extract_education(text),
            certifications=self._extract_certifications(text),
            file_path=file_path,
            content_hash=self._hash_content(text),
        )
        
        return metadata
    
    def _extract_name(self, text: str) -> str:
        """Extract candidate name (usually first line or near top)"""
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        if lines:
            # Usually the first non-empty line is the name
            return lines[0][:100]
        return "Unknown"
    
    def _extract_email(self, text: str) -> Optional[str]:
        """Extract email address"""
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(email_pattern, text)
        return match.group(0) if match else None
    
    def _extract_phone(self, text: str) -> Optional[str]:
        """Extract phone number"""
        # Matches various phone formats
        phone_pattern = r'(?:\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        match = re.search(phone_pattern, text)
        return match.group(0) if match else None
    
    def _extract_skills(self, text: str) -> List[str]:
        """Extract technical skills"""
        text_lower = text.lower()
        found_skills = set()
        
        for category, skills in self.COMMON_SKILLS.items():
            for skill in skills:
                if skill in text_lower:
                    found_skills.add(skill.title())
        
        return sorted(list(found_skills))
    
    def _extract_experience_years(self, text: str) -> int:
        """Estimate years of experience from text"""
        # Look for patterns like "5+ years", "5 years experience"
        pattern = r'(\d+)\+?\s*(?:years?|yrs?)'
        matches = re.findall(pattern, text.lower())
        
        if matches:
            years = [int(m) for m in matches]
            return max(years)
        return 0
    
    def _extract_education(self, text: str) -> List[str]:
        """Extract education degrees"""
        education = []
        degrees = ['bachelors', 'masters', 'phd', 'diploma', 'certificate', 
                   'bs', 'ms', 'ba', 'ma', 'b.s', 'm.s', 'b.a', 'm.a']
        
        text_lower = text.lower()
        for degree in degrees:
            if degree in text_lower:
                education.append(degree.title())
        
        return education
    
    def _extract_certifications(self, text: str) -> List[str]:
        """Extract certifications"""
        certifications = []
        cert_patterns = ['aws certified', 'gcp certified', 'azure certified', 'pmp', 'scrum']
        
        text_lower = text.lower()
        for pattern in cert_patterns:
            if pattern in text_lower:
                certifications.append(pattern.title())
        
        return certifications
    
    def _hash_content(self, text: str) -> str:
        """Generate hash of content"""
        return hashlib.md5(text.encode()).hexdigest()


class EmbeddingGenerator:
    """Generate embeddings using multiple providers"""
    
    def __init__(self, provider: str = 'openai', model: str = None):
        """
        Initialize embedding generator
        
        Args:
            provider: 'openai', 'huggingface', or 'cohere'
            model: Specific model to use
        """
        self.provider = provider
        self.model = model or self._default_model(provider)
        self._initialize_provider()
    
    def _default_model(self, provider: str) -> str:
        """Get default model for provider"""
        defaults = {
            'openai': 'text-embedding-3-small',
            'huggingface': 'sentence-transformers/all-MiniLM-L6-v2',
            'cohere': 'embed-english-v3.0',
        }
        return defaults.get(provider, defaults['huggingface'])
    
    def _initialize_provider(self):
        """Initialize embedding provider"""
        try:
            if self.provider == 'openai':
                from openai import OpenAI
                self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
            elif self.provider == 'huggingface':
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer(self.model)
            elif self.provider == 'cohere':
                import cohere
                self.client = cohere.Client(api_key=os.getenv('COHERE_API_KEY'))
        except ImportError:
            print(f"Warning: {self.provider} provider not fully available. Using fallback.")
    
    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for text"""
        try:
            if self.provider == 'openai':
                response = self.client.embeddings.create(
                    model=self.model,
                    input=text
                )
                return np.array(response.data[0].embedding)
            
            elif self.provider == 'huggingface':
                embedding = self.model.encode(text, convert_to_numpy=True)
                return embedding
            
            elif self.provider == 'cohere':
                response = self.client.embed(
                    texts=[text],
                    model=self.model
                )
                return np.array(response.embeddings[0])
        
        except Exception as e:
            print(f"Error generating embedding: {e}")
            # Return random embedding as fallback
            return np.random.rand(384)
    
    def embed_batch(self, texts: List[str]) -> List[np.ndarray]:
        """Generate embeddings for multiple texts"""
        embeddings = []
        for text in texts:
            embeddings.append(self.embed_text(text))
        return embeddings


class ResumeRAG:
    """Main RAG system for resume management"""
    
    def __init__(self, 
                 vectorstore_path: str = './vectorstore',
                 embedding_provider: str = 'huggingface',
                 chunk_size: int = 500):
        """
        Initialize RAG system
        
        Args:
            vectorstore_path: Path to store ChromaDB
            embedding_provider: Embedding service provider
            chunk_size: Size of text chunks
        """
        self.vectorstore_path = vectorstore_path
        self.chunk_size = chunk_size
        
        # Initialize components
        self.chunker = ResumeChunker(chunk_size=chunk_size)
        self.metadata_extractor = MetadataExtractor()
        self.embedding_generator = EmbeddingGenerator(provider=embedding_provider)
        
        # Initialize ChromaDB
        settings = Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory=vectorstore_path,
            anonymized_telemetry=False,
        )
        self.client = chromadb.Client(settings)
        self.collection = self.client.get_or_create_collection(
            name="resumes",
            metadata={"hnsw:space": "cosine"}
        )
        
        self.resume_metadata_store = {}
    
    def process_resume(self, file_path: str) -> bool:
        """
        Process a single resume file
        
        Args:
            file_path: Path to resume file (PDF or TXT)
            
        Returns:
            Success status
        """
        try:
            # Load document
            text = self._load_document(file_path)
            if not text:
                print(f"Failed to load {file_path}")
                return False
            
            # Extract metadata
            metadata = self.metadata_extractor.extract_metadata(text, file_path)
            
            # Chunk document
            chunks = self.chunker.chunk_resume(text, asdict(metadata))
            
            # Generate embeddings and store
            for chunk_text, chunk_metadata in chunks:
                embedding = self.embedding_generator.embed_text(chunk_text)
                
                # Create unique ID
                chunk_id = f"{metadata.content_hash}_{chunk_metadata['chunk_index']}"
                
                # Add to ChromaDB
                self.collection.add(
                    ids=[chunk_id],
                    documents=[chunk_text],
                    embeddings=[embedding.tolist()],
                    metadatas=[chunk_metadata]
                )
            
            # Store resume metadata
            self.resume_metadata_store[metadata.content_hash] = metadata
            print(f"✓ Processed: {metadata.name} ({metadata.experience_years}+ years)")
            
            return True
        
        except Exception as e:
            print(f"✗ Error processing {file_path}: {e}")
            return False
    
    def process_directory(self, directory: str) -> Dict:
        """
        Process all resumes in a directory
        
        Args:
            directory: Directory containing resume files
            
        Returns:
            Processing statistics
        """
        stats = {'processed': 0, 'failed': 0, 'total': 0}
        
        directory = Path(directory)
        for file_path in directory.glob('*'):
            if file_path.suffix.lower() in ['.pdf', '.txt']:
                stats['total'] += 1
                if self.process_resume(str(file_path)):
                    stats['processed'] += 1
                else:
                    stats['failed'] += 1
        
        self.collection.persist()
        return stats
    
    def search_resumes(self, query: str, k: int = 10) -> List[Dict]:
        """
        Search for resumes similar to query
        
        Args:
            query: Search query
            k: Number of results to return
            
        Returns:
            List of matching resumes with scores
        """
        # Generate embedding for query
        query_embedding = self.embedding_generator.embed_text(query)
        
        # Search in ChromaDB
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=k
        )
        
        matches = []
        if results['documents'] and len(results['documents']) > 0:
            for i, (doc, metadata, distance) in enumerate(zip(
                results['documents'][0],
                results['metadatas'][0],
                results['distances'][0]
            )):
                # Convert distance to similarity score (0-1)
                similarity = 1 - (distance / 2)  # For cosine distance
                
                matches.append({
                    'rank': i + 1,
                    'chunk_text': doc,
                    'metadata': metadata,
                    'similarity_score': float(similarity),
                })
        
        return matches
    
    def get_resume_metadata(self, resume_hash: str) -> Optional[ResumeMetadata]:
        """Get stored metadata for a resume"""
        return self.resume_metadata_store.get(resume_hash)
    
    def _load_document(self, file_path: str) -> str:
        """Load document from file"""
        file_path = Path(file_path)
        
        if file_path.suffix.lower() == '.pdf':
            return self._load_pdf(file_path)
        elif file_path.suffix.lower() == '.txt':
            return self._load_text(file_path)
        else:
            return None
    
    def _load_pdf(self, file_path: Path) -> str:
        """Load text from PDF"""
        try:
            text = []
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text.append(page.extract_text())
            return '\n'.join(text)
        except Exception as e:
            print(f"Error reading PDF: {e}")
            return None
    
    def _load_text(self, file_path: Path) -> str:
        """Load text from text file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"Error reading text file: {e}")
            return None
    
    def export_metadata(self, output_path: str):
        """Export all resume metadata to JSON"""
        metadata_list = [asdict(m) for m in self.resume_metadata_store.values()]
        with open(output_path, 'w') as f:
            json.dump(metadata_list, f, indent=2)
        print(f"Exported metadata to {output_path}")


if __name__ == "__main__":
    # Example usage
    rag = ResumeRAG(vectorstore_path='./vectorstore')
    
    # Process resumes
    stats = rag.process_directory('./data/resumes')
    print(f"\nProcessing Summary: {stats}")
    
    # Search example
    results = rag.search_resumes("Python machine learning expert", k=5)
    for result in results:
        print(f"Rank {result['rank']}: {result['similarity_score']:.2%}")
