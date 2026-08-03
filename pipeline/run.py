import subprocess
from pull                import pull
from pull_call_summaries import pull_call_summaries
from extract_signals     import extract_signals
from coverage            import coverage
from pipe_create         import pipe_create

NOTEBOOK = 'notebooks/win_probability.ipynb'

if __name__ == '__main__':
    print('--- Step 1: pull ---');            pull()
    print('--- Step 2: call summaries ---');   pull_call_summaries()
    print('--- Step 3: call signals ---');     extract_signals()
    print('--- Step 4: model ---')
    subprocess.run(['jupyter', 'nbconvert', '--to', 'notebook',
                    '--execute', '--inplace', NOTEBOOK], check=True)
    print('--- Step 5: coverage ---');         coverage()
    print('--- Step 6: pipe create ---');      pipe_create()
    print('Done. Outputs in output/ (parquet + json)')
