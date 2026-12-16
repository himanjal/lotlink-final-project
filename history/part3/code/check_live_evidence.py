"""Verify teammates' archived POSTGRES and AZURE evidence (no credentials required).
This script cannot execute remote services; it only checks returned run evidence.
Usage: python code/check_live_evidence.py --postgres evidence/postgres_DATE --azure evidence/azure_DATE
"""
import argparse, json
from pathlib import Path
import pandas as pd

def check_postgres(folder:Path):
    log=(folder/'database_verification.txt').read_text(errors='replace')
    assert 'ALL DATABASE VERIFICATION CHECKS PASSED' in log, 'No Postgres verification success marker'
    assert 'six dated, same-vehicle document suggestions' in log, 'Date/vehicle/source checks missing'
    use=(folder/'use_case_queries.txt').read_text(errors='replace')
    assert 'query_order' in use and 'earlier_note_blob' in use, 'Integrated service query 7 is missing'
    bench=(folder/'index_benchmark_explain.txt').read_text(errors='replace')
    assert 'Execution Time:' in bench, 'Real EXPLAIN ANALYZE output missing'
    assert (folder/'postgres_version.txt').is_file()
    return {'schema_verified':True,'historical_service_links_verified':True,'sql_benchmark_executed':True}

def check_azure(folder:Path):
    status=(folder/'status.txt').read_text().strip()
    assert status in ('Completed','Succeeded'), f'Cloud job is {status!r}'
    assert (folder/'job_name.txt').read_text().strip()
    assert (folder/'job_metadata.json').is_file()
    assert (folder/'streamed_logs.txt').is_file()
    def locate(name):
        matches=list(folder.rglob(name))
        assert matches, f'Missing downloaded Azure output: {name}'
        return matches[0]
    metrics=json.loads(locate('service_business_evaluation.json').read_text())
    assert metrics['strict_same_vehicle_history']['queries_with_earlier_notes']==5
    assert metrics['strict_same_vehicle_history']['candidate_note_pairs']==6
    assert metrics['all_corpus_proxy']['tfidf_top1_same_concern_count']==17
    assert metrics['all_corpus_proxy']['lexical_jaccard_top1_same_concern_count']==17
    cloud=json.loads(locate('cloud_analytics_summary.json').read_text())
    assert cloud['strict_vehicle_history_queries']==5 and cloud['prior_same_vehicle_note_pairs']==6
    assert abs(cloud['holdout_accuracy_exploratory']-20/26)<1e-8
    assert abs(cloud['holdout_macro_f1_exploratory']-0.6678477078477079)<1e-8
    assert len(pd.read_csv(locate('nhtsa_26_holdout_recomputed.csv')))==26
    assert len(pd.read_csv(locate('service_history_candidates.csv')))==6
    return {'remote_job_status':status,'service_evaluation_verified':True,'saved_predictions_verified':True}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--postgres',type=Path);p.add_argument('--azure',type=Path);a=p.parse_args()
    assert a.postgres or a.azure, 'Provide at least one evidence folder'
    out={}
    if a.postgres:out['postgres']=check_postgres(a.postgres)
    if a.azure:out['azure']=check_azure(a.azure)
    print(json.dumps({'status':'PASS: returned live evidence appears complete','details':out},indent=2))
    print('Review actual SQL timings, source data, run identity and Azure screenshot manually before final claims.')
