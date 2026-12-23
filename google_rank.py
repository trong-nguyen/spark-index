"""Run in separate .ydf environment with Google's Yggdrasil Decision Forests."""
import sys
from pathlib import Path
import numpy as np
import ydf


def frame(x):
    return {f"signal{i}":col.astype(np.float32) for i,col in enumerate(x.T)}


if __name__=="__main__":
    kind=sys.argv[1]
    data=np.load(Path(".cache")/(kind+".npz"))
    learner=ydf.GradientBoostedTreesLearner(
        label="label",ranking_group="query",task=ydf.Task.RANKING,
        loss="LAMBDA_MART_NDCG",ndcg_truncation=5,num_threads=1,
        num_trees=70,max_depth=4,random_seed=17,early_stopping="NONE",validation_ratio=0.)
    model=learner.train(dict(frame(data["x"]),label=data["y"].astype(np.float32),
                             query=data["group"]),verbose=0)
    pred=model.predict(frame(data["test"]))
    np.save(Path(".cache")/(kind+"-ydf.npy"),pred)


