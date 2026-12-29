"""Keep browser/codec crashes outside Cutroom's local HTTP service."""
from pathlib import Path
import sys,lab,quality
if __name__=='__main__':
    target=Path(sys.argv[3])
    try:quality.research_one(Path(sys.argv[1]),int(sys.argv[2]),target)
    except Exception as err:lab.save(target,dict(error=str(err).splitlines()[0][:180] if str(err) else type(err).__name__))
