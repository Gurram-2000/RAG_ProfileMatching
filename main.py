#!/usr/bin/env python3
"""
Main execution script for RAG Resume-Job Matching System

Demonstrates complete pipeline:
1. Load and process resumes
2. Create vector embeddings
3. Match jobs to resumes
4. Generate performance metrics
5. Export results
"""

import json
import sys
import time
from pathlib import Path
from tabulate import tabulate

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from resume_rag import ResumeRAG
from job_matcher import JobMatcher


def main():
    print("\n" + "="*80)
    print("RAG PROFILE MATCHING SYSTEM - MAIN EXECUTION")
    print("="*80 + "\n")
    
    # Configuration
    vectorstore_path = './vectorstore'
    resumes_dir = './data/resumes'
    jobs_dir = './data/job_descriptions'
    
    # Step 1: Initialize RAG System
    print("[1/4] Initializing RAG System...")
    print("-" * 80)
    start_time = time.time()
    
    rag = ResumeRAG(
        vectorstore_path=vectorstore_path,
        embedding_provider='huggingface',
        chunk_size=500
    )
    print(f"✓ RAG System initialized (using HuggingFace embeddings)")
    print(f"  Vectorstore: {vectorstore_path}")
    print()
    
    # Step 2: Process Resumes
    print("[2/4] Processing Resume Directory...")
    print("-" * 80)
    resume_start = time.time()
    
    stats = rag.process_directory(resumes_dir)
    
    resume_time = time.time() - resume_start
    print(f"\n✓ Resume Processing Complete")
    print(f"  - Processed: {stats['processed']}")
    print(f"  - Failed: {stats['failed']}")
    print(f"  - Total Time: {resume_time:.2f}s")
    if stats['processed'] > 0:
        print(f"  - Avg Time/Resume: {resume_time/stats['processed']:.3f}s")
    print()
    
    if stats['processed'] == 0:
        print("✗ No resumes were processed. Exiting.")
        return
    
    # Step 3: Match Jobs to Resumes
    print("[3/4] Matching Job Descriptions to Resumes...")
    print("-" * 80)
    
    matcher = JobMatcher(rag)
    job_files = list(Path(jobs_dir).glob('*.json'))
    
    all_results = []
    job_timings = []
    
    for job_file in sorted(job_files):
        with open(job_file, 'r') as f:
            job_data = json.load(f)
        
        job_start = time.time()
        results = matcher.match_job_to_resumes(
            job_description=job_data['description'],
            job_title=job_data['title'],
            k=10
        )
        elapsed = time.time() - job_start
        
        job_timings.append(elapsed)
        all_results.append(results)
        
        # Display summary
        top_match = results['top_matches'][0]
        print(f"\n{job_data['title']}")
        print(f"  Top Match: {top_match['candidate_name']} ({top_match['match_score']:.1f}/100)")
        print(f"  Processing Time: {elapsed:.3f}s")
    
    print("\n✓ Job Matching Complete")
    print(f"  - Total Jobs Processed: {len(all_results)}")
    print(f"  - Avg Time/Job: {sum(job_timings)/len(job_timings):.3f}s")
    print()
    
    # Step 4: Performance Metrics
    print("[4/4] Performance Metrics & Export...")
    print("-" * 80)
    
    # Collect all match scores
    all_scores = []
    for result in all_results:
        for match in result['top_matches']:
            all_scores.append(match['match_score'])
    
    # Quality distribution
    high_quality = sum(1 for s in all_scores if s >= 70)
    medium_quality = sum(1 for s in all_scores if 40 <= s < 70)
    low_quality = sum(1 for s in all_scores if s < 40)
    
    # Create metrics table
    import numpy as np
    metrics_table = [
        ['Total Matches', len(all_scores)],
        ['Average Score', f"{np.mean(all_scores):.2f}/100"],
        ['Median Score', f"{np.median(all_scores):.2f}/100"],
        ['Std Deviation', f"{np.std(all_scores):.2f}"],
        ['High Quality (≥70)', f"{high_quality} ({100*high_quality/len(all_scores):.1f}%)"],
        ['Medium Quality (40-70)', f"{medium_quality} ({100*medium_quality/len(all_scores):.1f}%)"],
        ['Low Quality (<40)', f"{low_quality} ({100*low_quality/len(all_scores):.1f}%)"],
    ]
    
    print("\nMatch Score Statistics:")
    print(tabulate(metrics_table, headers=['Metric', 'Value'], tablefmt='grid'))
    
    # Export results
    results_file = 'results_job_matching.json'
    with open(results_file, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\n✓ Results exported to: {results_file}")
    
    # Summary
    print("\n" + "="*80)
    print("EXECUTION SUMMARY")
    print("="*80)
    print(f"✓ Resumes Processed: {stats['processed']}")
    print(f"✓ Job Descriptions Processed: {len(all_results)}")
    print(f"✓ Total Matches Generated: {len(all_scores)}")
    print(f"✓ Average Match Quality: {np.mean(all_scores):.1f}/100")
    print(f"✓ Total Execution Time: {time.time() - start_time:.2f}s")
    print("="*80 + "\n")
    
    # Display top match from first job
    if all_results:
        print("Sample Result (First Job - Top 3 Matches):")
        print("-" * 80)
        first_job = all_results[0]
        print(f"Job Title: {first_job['job_title']}")
        print(f"Required Skills: {', '.join(first_job['required_skills'][:5])}")
        print(f"\nTop Matches:")
        
        for i, match in enumerate(first_job['top_matches'][:3], 1):
            print(f"\n  {i}. {match['candidate_name']}")
            print(f"     Score: {match['match_score']:.1f}/100")
            print(f"     Matched Skills: {', '.join(match['matched_skills'][:3])}")
            print(f"     Reasoning: {match['reasoning'][:80]}...")
    
    print("\n✓ Execution completed successfully!")
    print("  Next Steps:")
    print("  - Review results_job_matching.json")
    print("  - Run Jupyter notebook for detailed analysis")
    print("  - Customize embedding provider or chunking strategy")


if __name__ == '__main__':
    main()
