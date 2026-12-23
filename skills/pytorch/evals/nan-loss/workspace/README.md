# detector

Classifies product photos as one of 6 defect types. Trained with focal loss (gamma 2) and
class weights, because defects are rare. The model is confident: logits reach the hundreds
late in training.
