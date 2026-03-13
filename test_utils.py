"""
Utility functions and test cases for RAG Profile Matching System
"""

import json
from pathlib import Path
from src.resume_rag import ResumeRAG, MetadataExtractor, ResumeChunker
from src.job_matcher import JobMatcher, JobDescriptionParser


def test_document_chunking():
    """Test intelligent document chunking"""
    print("\n" + "="*70)
    print("TEST 1: Document Chunking")
    print("="*70)
    
    sample_resume = """
    John Anderson
    john.anderson@email.com | (555) 123-4567
    
    PROFESSIONAL SUMMARY
    Experienced Machine Learning Engineer with 6+ years of expertise.
    
    EXPERIENCE
    Senior ML Engineer at DataTech (2020-Present)
    - Built ML pipelines processing 100M+ records
    - Deployed TensorFlow models to production
    
    SKILLS
    Python, TensorFlow, PyTorch, AWS, Docker, Kubernetes
    
    EDUCATION
    Master of Science in Machine Learning, Stanford (2017)
    """
    
    chunker = ResumeChunker(chunk_size=200, overlap=50)
    chunks = chunker._chunk_text(sample_resume)
    
    print(f"✓ Chunking Results:")
    print(f"  - Total chunks: {len(chunks)}")
    print(f"  - Avg size: {sum(len(c) for c in chunks)//len(chunks)} chars")
    for i, chunk in enumerate(chunks[:2], 1):
        print(f"\n  Chunk {i} ({len(chunk)} chars):")
        print(f"    {chunk[:100]}...")
    
    return True


def test_metadata_extraction():
    """Test metadata extraction from resume"""
    print("\n" + "="*70)
    print("TEST 2: Metadata Extraction")
    print("="*70)
    
    resume_text = open('./data/resumes/resume_1_john_anderson.txt', 'r').read()
    
    extractor = MetadataExtractor()
    metadata = extractor.extract_metadata(resume_text, "test_resume.txt")
    
    print(f"✓ Extracted Metadata:")
    print(f"  - Name: {metadata.name}")
    print(f"  - Email: {metadata.email}")
    print(f"  - Experience: {metadata.experience_years}+ years")
    print(f"  - Skills: {', '.join(metadata.skills[:5])}")
    print(f"  - Education: {', '.join(metadata.education)}")
    print(f"  - Certifications: {', '.join(metadata.certifications) if metadata.certifications else 'None'}")
    
    return metadata.experience_years > 0


def test_embedding_generation():
    """Test embedding generation"""
    print("\n" + "="*70)
    print("TEST 3: Embedding Generation")
    print("="*70)
    
    from src.resume_rag import EmbeddingGenerator
    
    gen = EmbeddingGenerator(provider='huggingface')
    text = "Senior Python developer with machine learning expertise"
    embedding = gen.embed_text(text)
    
    print(f"✓ Embedding Generated:")
    print(f"  - Embedding dimension: {len(embedding)}")
    print(f"  - First 5 values: {embedding[:5]}")
    print(f"  - L2 norm: {(embedding**2).sum()**0.5:.3f}")
    
    return len(embedding) > 0


def test_job_description_parsing():
    """Test job description parsing"""
    print("\n" + "="*70)
    print("TEST 4: Job Description Parsing")
    print("="*70)
    
    jd_text = """
    Senior Python Developer with 5+ years experience
    
    Must have:
    - Python proficiency
    - SQL expertise
    - AWS experience
    
    Nice to have:
    - Kubernetes
    - Docker
    
    Education: Bachelor's degree in Computer Science
    """
    
    parser = JobDescriptionParser()
    jd = parser.parse_job_description(jd_text, "Senior Python Developer")
    
    print(f"✓ Parsed Job Description:")
    print(f"  - Title: {jd.title}")
    print(f"  - Experience Required: {jd.experience_required}+ years")
    print(f"  - Required Skills: {', '.join(jd.required_skills)}")
    print(f"  - Must Have: {', '.join(jd.must_have_skills)}")
    print(f"  - Nice to Have: {', '.join(jd.nice_to_have_skills)}")
    print(f"  - Education: {', '.join(jd.education_required)}")
    
    return len(jd.required_skills) > 0


def test_semantic_search():
    """Test semantic search functionality"""
    print("\n" + "="*70)
    print("TEST 5: Semantic Search")
    print("="*70)
    
    print("Initializing RAG system...")
    rag = ResumeRAG(vectorstore_path='./vectorstore', embedding_provider='huggingface')
    
    # Process sample resumes
    print("Processing sample resumes...")
    stats = rag.process_directory('./data/resumes')
    print(f"  - Processed: {stats['processed']} resumes")
    
    # Perform search
    print("Performing semantic search...")
    query = "Machine learning expert with Python and TensorFlow"
    results = rag.search_resumes(query, k=5)
    
    print(f"✓ Search Results:")
    for i, result in enumerate(results[:3], 1):
        print(f"  {i}. Similarity: {result['similarity_score']:.3f}")
        print(f"     Candidate: {result['metadata'].get('name', 'Unknown')}")
        print(f"     Section: {result['metadata'].get('section', 'unknown')}")
    
    return len(results) > 0


def test_job_matching():
    """Test complete job matching pipeline"""
    print("\n" + "="*70)
    print("TEST 6: Complete Job Matching")
    print("="*70)
    
    print("Initializing system...")
    rag = ResumeRAG(vectorstore_path='./vectorstore', embedding_provider='huggingface')
    
    print("Processing resumes...")
    rag.process_directory('./data/resumes')
    
    print("Loading job description...")
    with open('./data/job_descriptions/job_1_ml_engineer.json', 'r') as f:
        job_data = json.load(f)
    
    print("Matching job to resumes...")
    matcher = JobMatcher(rag)
    results = matcher.match_job_to_resumes(
        job_description=job_data['description'],
        job_title=job_data['title'],
        k=10
    )
    
    print(f"✓ Job Matching Results:")
    print(f"  - Job Title: {results['job_title']}")
    print(f"  - Required Skills: {', '.join(results['required_skills'][:3])}")
    print(f"  - Total Matches: {len(results['top_matches'])}")
    
    if results['top_matches']:
        top = results['top_matches'][0]
        print(f"\n  Top Match:")
        print(f"    - Name: {top['candidate_name']}")
        print(f"    - Score: {top['match_score']:.1f}/100")
        print(f"    - Matched Skills: {', '.join(top['matched_skills'][:3])}")
        print(f"    - Reasoning: {top['reasoning'][:80]}...")
    
    return len(results['top_matches']) > 0


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*70)
    print("RAG PROFILE MATCHING SYSTEM - TEST SUITE")
    print("="*70)
    
    tests = [
        ("Document Chunking", test_document_chunking),
        ("Metadata Extraction", test_metadata_extraction),
        ("Embedding Generation", test_embedding_generation),
        ("Job Description Parsing", test_job_description_parsing),
        ("Semantic Search", test_semantic_search),
        ("Job Matching", test_job_matching),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, "✓ PASS" if result else "✗ FAIL"))
        except Exception as e:
            print(f"\n✗ Error: {str(e)}")
            results.append((name, f"✗ ERROR: {str(e)[:30]}"))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    for name, result in results:
        print(f"{name:.<40} {result}")
    
    passed = sum(1 for _, r in results if "PASS" in r)
    print(f"\nTotal: {passed}/{len(tests)} tests passed")
    print("="*70 + "\n")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        test_name = sys.argv[1].lower()
        if test_name == 'chunking':
            test_document_chunking()
        elif test_name == 'metadata':
            test_metadata_extraction()
        elif test_name == 'embedding':
            test_embedding_generation()
        elif test_name == 'parsing':
            test_job_description_parsing()
        elif test_name == 'search':
            test_semantic_search()
        elif test_name == 'matching':
            test_job_matching()
        else:
            print(f"Unknown test: {test_name}")
            print("Available tests: chunking, metadata, embedding, parsing, search, matching, all")
    else:
        # Run all tests by default
        run_all_tests()
