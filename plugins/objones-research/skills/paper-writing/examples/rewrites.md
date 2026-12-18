# Rewrites

Illustrative. The method "SparseMix" and every number below are invented.

## Contribution statement (G.2, G.4)

Before:

> We propose SparseMix, a novel and highly effective framework that fundamentally solves the efficiency problem of large vision models.

After:

> We introduce SparseMix, which routes each image patch to one of four small experts. On ImageNet classification it matches a dense ViT-B at 81.2% accuracy with 40% fewer FLOPs (floating-point operations), and the saving holds for three model sizes.

The rewrite drops "novel" and "highly effective" (L.5), replaces "fundamentally solves" with the measured claim and its conditions (G.4), and spells out FLOPs at first use (T.1).

## Citation commands (C.1, C.6)

Before:

> \citep{he2016deep} show that identity shortcuts ease optimization. This holds for deeper networks too\citep{he2016deep}.

After:

> \citet{he2016deep} show that identity shortcuts ease optimization. This holds for deeper networks too~\citep{he2016deep}.

The first citation is the subject of the sentence, so it is `\citet`. The second has no space before it.

## Chained sentence (L.1, L.3)

Before:

> Our method, which is a method that uses sparse routing, achieves strong results across all benchmarks, highlighting the importance of sparsity, and it also reduces memory, demonstrating its practicality.

After:

> SparseMix uses sparse routing. It improves accuracy on all five benchmarks and uses 30% less memory.

"Which is a method that uses" becomes "uses" (L.1). The trailing "-ing" clauses become a second sentence, and the evaluative ones go, since the numbers make the point (L.3).

## Unsupported consensus (L.10)

Before:

> It is widely believed that larger batches hurt generalization.

After, with a source:

> \citet{keskar2017large} report that larger batches hurt generalization.

After, without one:

> In our experiments, batches above 4096 lower validation accuracy by 0.8 points.

(`keskar2017large` is shown for illustration only and is not in the template bibliography. Verify any entry with `check_citations.py` before citing it.)

## Conclusion (S.8)

Before (repeats the abstract):

> We presented SparseMix, a sparse routing method. It matches dense models with fewer FLOPs on ImageNet.

After (adds interpretation and limits):

> SparseMix matches dense models with 40% fewer FLOPs, which suggests that most patches need little computation. We tested only classification; dense prediction tasks such as segmentation may need every patch, and the routing could cost accuracy there. Testing that is the next step.

## Section titles (S.4, S.7)

| Before | After |
|---|---|
| Analysis of the Learned Routing Patterns in Detail | Where Do Patches Go? |
| Applications | Routing for Detection |
| Experimental Results and Comparisons | Results |
