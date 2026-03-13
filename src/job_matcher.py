"""
Job Matching Engine - Semantic Search and Ranking
Implements job-resume matching with hybrid search and scoring
"""

import json
import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import numpy as np
from resume_rag import ResumeRAG, EmbeddingGenerator


@dataclass
class JobDescription:
    """Structured job description"""
    title: str
    description: str
    required_skills: List[str]
    must_have_skills: List[str]
    nice_to_have_skills: List[str]
    experience_required: int = 0
    education_required: List[str] = None
    location: str = ""
    salary_range: str = ""
    
    def __post_init__(self):
        if self.education_required is None:
            self.education_required = []


@dataclass
class JobMatch:
    """Job matching result"""
    candidate_name: str
    resume_path: str
    match_score: float
    semantic_score: float
    keyword_score: float
    matched_skills: List[str]
    missing_must_have: List[str]
    relevant_excerpts: List[str]
    reasoning: str
    metadata: Dict = None


class JobDescriptionParser:
    """Parse and extract structure from job descriptions"""
    
    # Common skill keywords for different domains
    SKILL_KEYWORDS = {
        'programming': ['python', 'java', 'javascript', 'cpp', 'c++', 'csharp', 'go', 'rust'],
        'web': ['react', 'angular', 'vue', 'html', 'css', 'nodejs', 'django', 'flask', 'rest'],
        'data': ['sql', 'nosql', 'hadoop', 'spark', 'tensorflow', 'pytorch', 'pandas', 'numpy'],
        'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'jenkins'],
        'ml': ['machine learning', 'deep learning', 'nlp', 'computer vision', 'regression', 'classification'],
        'soft': ['communication', 'leadership', 'teamwork', 'problem-solving', 'analytical'],
    }
    
    def parse_job_description(self, jd_text: str, title: str = "") -> JobDescription:
        """
        Parse job description and extract structured data
        
        Args:
            jd_text: Job description text
            title: Job title
            
        Returns:
            Structured JobDescription object
        """
        jd_lower = jd_text.lower()
        
        required_skills = self._extract_skills(jd_text)
        must_have = self._extract_must_have_skills(jd_text)
        nice_to_have = self._extract_nice_to_have_skills(jd_text)
        exp_years = self._extract_experience_requirement(jd_text)
        education = self._extract_education_requirement(jd_text)
        
        return JobDescription(
            title=title or "Untitled Position",
            description=jd_text,
            required_skills=required_skills,
            must_have_skills=must_have,
            nice_to_have_skills=nice_to_have,
            experience_required=exp_years,
            education_required=education,
        )
    
    def _extract_skills(self, text: str) -> List[str]:
        """Extract all technical skills from text"""
        text_lower = text.lower()
        found_skills = set()
        
        for category, skills in self.SKILL_KEYWORDS.items():
            for skill in skills:
                if skill in text_lower:
                    found_skills.add(skill.title())
        
        return sorted(list(found_skills))
    
    def _extract_must_have_skills(self, text: str) -> List[str]:
        """Extract must-have requirements"""
        must_have = []
        
        # Look for "must have", "required", "mandatory" sections
        patterns = [
            r'(?:must have|required|mandatory)[:\s]+([^.]+(?:\.[^.]*)?)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                must_have.append(match.strip())
        
        # Extract skills mentioned as requirements
        required_skills = self._extract_skills(text)
        return required_skills[:3] if required_skills else []
    
    def _extract_nice_to_have_skills(self, text: str) -> List[str]:
        """Extract nice-to-have requirements"""
        nice_to_have = []
        
        # Look for "nice to have", "preferred" sections
        patterns = [
            r'(?:nice to have|preferred|advantage)[:\s]+([^.]+(?:\.[^.]*)?)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                nice_to_have.append(match.strip())
        
        return nice_to_have
    
    def _extract_experience_requirement(self, text: str) -> int:
        """Extract years of experience requirement"""
        pattern = r'(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)?'
        matches = re.findall(pattern, text.lower())
        
        if matches:
            years = [int(m) for m in matches]
            return min(years)
        return 0
    
    def _extract_education_requirement(self, text: str) -> List[str]:
        """Extract education requirements"""
        education = []
        degrees = ['bachelors', 'masters', 'phd', 'diploma', 'bs', 'ms', 'ba', 'ma']
        
        text_lower = text.lower()
        for degree in degrees:
            if degree in text_lower:
                education.append(degree.title())
        
        return education


class HybridSearchEngine:
    """Hybrid search combining semantic and keyword matching"""
    
    def __init__(self, rag_system: ResumeRAG):
        """
        Initialize hybrid search engine
        
        Args:
            rag_system: Initialized ResumeRAG system
        """
        self.rag = rag_system
        self.embedding_gen = rag_system.embedding_generator
    
    def hybrid_search(self, 
                     query: str, 
                     must_have_skills: List[str],
                     k: int = 10,
                     semantic_weight: float = 0.7) -> List[Dict]:
        """
        Perform hybrid search with semantic + keyword matching
        
        Args:
            query: Search query
            must_have_skills: Skills that must be present
            k: Number of results
            semantic_weight: Weight for semantic matching (0-1)
            
        Returns:
            Ranked search results
        """
        # Semantic search
        semantic_results = self.rag.search_resumes(query, k=k*2)
        
        # Build scoring dictionary
        scored_results = {}
        
        for result in semantic_results:
            chunk_id = result['metadata'].get('file_path', 'unknown')
            semantic_score = result['similarity_score']
            
            if chunk_id not in scored_results:
                scored_results[chunk_id] = {
                    'semantic_score': semantic_score,
                    'keyword_matches': 0,
                    'has_all_must_have': False,
                    'chunks': []
                }
            
            scored_results[chunk_id]['chunks'].append(result)
            
            # Keyword matching
            chunk_text_lower = result['chunk_text'].lower()
            for skill in must_have_skills:
                if skill.lower() in chunk_text_lower:
                    scored_results[chunk_id]['keyword_matches'] += 1
            
            # Check if all must-have skills are present in entire document
            resume_path = result['metadata'].get('file_path', '')
            # This would need access to full resume text (simplified here)
        
        # Rank results
        ranked = []
        for file_path, scores in scored_results.items():
            keyword_weight = 1.0 - semantic_weight
            keyword_score = min(1.0, scores['keyword_matches'] / max(1, len(must_have_skills)))
            
            hybrid_score = (
                semantic_weight * scores['semantic_score'] +
                keyword_weight * keyword_score
            )
            
            ranked.append({
                'resume_path': file_path,
                'semantic_score': scores['semantic_score'],
                'keyword_score': keyword_score,
                'hybrid_score': hybrid_score,
                'keyword_matches': scores['keyword_matches'],
                'chunks': scores['chunks']
            })
        
        # Sort by hybrid score
        ranked.sort(key=lambda x: x['hybrid_score'], reverse=True)
        return ranked[:k]


class JobMatcher:
    """Main job matching engine"""
    
    def __init__(self, rag_system: ResumeRAG):
        """
        Initialize job matcher
        
        Args:
            rag_system: Initialized ResumeRAG system
        """
        self.rag = rag_system
        self.jd_parser = JobDescriptionParser()
        self.search_engine = HybridSearchEngine(rag_system)
    
    def match_job_to_resumes(self,
                            job_description: str,
                            job_title: str = "",
                            k: int = 10) -> Dict:
        """
        Find top matching resumes for a job description
        
        Args:
            job_description: Job description text
            job_title: Job title
            k: Number of matches to return
            
        Returns:
            Dictionary with job info and top matches
        """
        # Parse job description
        jd = self.jd_parser.parse_job_description(job_description, job_title)
        
        # Perform hybrid search
        search_query = f"{jd.title} {' '.join(jd.required_skills)}"
        search_results = self.search_engine.hybrid_search(
            query=search_query,
            must_have_skills=jd.must_have_skills,
            k=k
        )
        
        # Score and rank matches
        matches = []
        for result in search_results:
            match = self._score_match(
                job_desc=jd,
                search_result=result
            )
            matches.append(match)
        
        # Sort by score
        matches.sort(key=lambda x: x.match_score, reverse=True)
        
        return {
            'job_description': job_description,
            'job_title': jd.title,
            'required_skills': jd.required_skills,
            'must_have_skills': jd.must_have_skills,
            'experience_required': jd.experience_required,
            'top_matches': [asdict(m) for m in matches[:k]]
        }
    
    def _score_match(self, 
                    job_desc: JobDescription,
                    search_result: Dict) -> JobMatch:
        """
        Score a resume against job requirements
        
        Args:
            job_desc: Parsed job description
            search_result: Search result from hybrid search
            
        Returns:
            Scored job match
        """
        metadata = search_result['chunks'][0]['metadata'] if search_result['chunks'] else {}
        resume_skills = metadata.get('skills', [])
        candidate_name = metadata.get('name', 'Unknown')
        resume_path = search_result['resume_path']
        
        # Calculate skill match
        matched_skills = [s for s in resume_skills if s.lower() in 
                         [sk.lower() for sk in job_desc.required_skills]]
        
        missing_must_have = [s for s in job_desc.must_have_skills 
                           if s.lower() not in [sk.lower() for sk in resume_skills]]
        
        # Calculate experience match
        candidate_exp = metadata.get('experience_years', 0)
        exp_score = 1.0 if candidate_exp >= job_desc.experience_required else (
            candidate_exp / max(1, job_desc.experience_required)
        )
        
        # Calculate education match
        candidate_edu = metadata.get('education', [])
        edu_match = any(req.lower() in [e.lower() for e in candidate_edu] 
                       for req in job_desc.education_required)
        edu_score = 1.0 if edu_match or not job_desc.education_required else 0.5
        
        # Calculate overall scores
        skill_score = len(matched_skills) / max(1, len(job_desc.required_skills))
        semantic_score = search_result['semantic_score']
        keyword_score = search_result['keyword_score']
        
        # Composite score (0-100)
        match_score = (
            skill_score * 0.4 +
            semantic_score * 0.3 +
            exp_score * 0.2 +
            edu_score * 0.1
        ) * 100
        
        # Penalty for missing must-have skills
        penalty = len(missing_must_have) * 5
        match_score = max(0, match_score - penalty)
        
        # Extract relevant excerpts
        relevant_excerpts = [
            chunk['chunk_text'][:200] + "..." 
            for chunk in search_result['chunks'][:2]
        ]
        
        # Generate reasoning
        reasoning = self._generate_reasoning(
            matched_skills=matched_skills,
            candidate_exp=candidate_exp,
            job_exp=job_desc.experience_required,
            missing_skills=missing_must_have,
            education_match=edu_match
        )
        
        return JobMatch(
            candidate_name=candidate_name,
            resume_path=resume_path,
            match_score=match_score,
            semantic_score=semantic_score,
            keyword_score=keyword_score,
            matched_skills=matched_skills,
            missing_must_have=missing_must_have,
            relevant_excerpts=relevant_excerpts,
            reasoning=reasoning,
            metadata=metadata
        )
    
    def _generate_reasoning(self,
                          matched_skills: List[str],
                          candidate_exp: int,
                          job_exp: int,
                          missing_skills: List[str],
                          education_match: bool) -> str:
        """Generate human-readable match reasoning"""
        reasons = []
        
        if matched_skills:
            reasons.append(f"Strong match with {len(matched_skills)} required skills: {', '.join(matched_skills[:3])}")
        
        if candidate_exp >= job_exp:
            reasons.append(f"Meets experience requirement ({candidate_exp}+ years required: {job_exp}+)")
        else:
            reasons.append(f"Below experience requirement ({candidate_exp} vs {job_exp} required)")
        
        if missing_skills:
            reasons.append(f"Missing critical skills: {', '.join(missing_skills)}")
        
        if education_match:
            reasons.append("Matches education requirements")
        
        return "; ".join(reasons) if reasons else "Limited match found"
    
    def load_job_description_file(self, file_path: str) -> Dict:
        """Load job description from file"""
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            # Try to parse as JSON first
            try:
                jd_dict = json.loads(content)
                return self.match_job_to_resumes(
                    job_description=jd_dict.get('description', ''),
                    job_title=jd_dict.get('title', '')
                )
            except json.JSONDecodeError:
                # Fall back to plain text
                return self.match_job_to_resumes(
                    job_description=content,
                    job_title=file_path.stem
                )
        except Exception as e:
            print(f"Error loading job description: {e}")
            return {}


if __name__ == "__main__":
    # Example usage
    rag = ResumeRAG()
    matcher = JobMatcher(rag)
    
    # Example job description
    sample_jd = """
    Senior Python Developer
    
    We are looking for an experienced Python developer with strong ML background.
    
    Requirements:
    - 5+ years of Python development
    - Experience with TensorFlow or PyTorch
    - Must have: SQL, AWS, Docker
    - Nice to have: Kubernetes, GCP
    
    Education: Bachelor's degree in Computer Science
    """
    
    results = matcher.match_job_to_resumes(sample_jd, "Senior Python Developer")
    print(json.dumps(results, indent=2))
