import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, ConfusionMatrixDisplay
import joblib
import os
from datetime import datetime



# CONFIG
file_path = "responses.xlsx"
model_version = datetime.now().strftime("%Y%m%d_%H%M%S")
model_filename = f"chatbot_response_model_v{model_version}.pkl"



#Load Dataset
print("Loading dataset")


if not os.path.exists("C:\ Users\DELL\Downloads\extended_responses"):
    raise FileNotFoundError(f"Dataset not found at: {"C:\ Users\DELL\Downloads\extended_responses"}")


#Read the File
df = pd.read_excel("C:\ Users\DELL\Downloads\extended_responses")


required_columns = ["User Input", "Bot Response"]
if not all(col in df.columns for col in required_columns):
    raise ValueError(f"Missing columns in dataset. Required: {required_columns}")


X = df["User Input"]
y = df["Bot Response"]


print(f"✅ Loaded {len(df)} samples.")

#Split Data
print("xSplitting dataset...")
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y)


print(f"🔹 Training samples: {len(X_train)}")
print(f"🔹 Testing samples: {len(X_test)}")


#Build ML Pipeline
print("Building model pipeline...")
pipeline = Pipeline([
    ("tfidf", TfidfVectorizer()),
    ("clf", LogisticRegression(max_iter=1000))
])



#Train the Model
print("Training model...")
pipeline.fit(X_train, y_train)
print("✅ Model training complete.")


#Evaluate
print("Evaluating model...")
y_pred = pipeline.predict(X_test)
accuracy = pipeline.score(X_test, y_test)
print(f"🔍 Accuracy: {accuracy:.2f}\n")


print("📋 Classification Report:")
print(classification_report(y_test, y_pred))



# Confusion Matrix Plot
print("📊 Confusion Matrix:")
conf_matrix = confusion_matrix(y_test, y_pred, labels=np.unique(y))
disp = ConfusionMatrixDisplay(confusion_matrix=conf_matrix, display_labels=np.unique(y))
disp.plot(xticks_rotation=90, cmap='Blues')
plt.tight_layout()
plt.savefig("confusion_matrix.png")
print("🖼 Confusion matrix saved as: confusion_matrix.png")


#Save Model
print(f"\n💾 Saving model to: {model_filename}")
joblib.dump(pipeline, model_filename)
print("✅ Model saved successfully.")



#Inference Examples
def test_inference(model, inputs):
    print("\n🔎 Inference on sample inputs:")
    for input_text in inputs:
        response = model.predict([input_text])[0]
        print(f"👤 You: {input_text}")
        print(f"🤖 Bot: {response}\n")


sample_inputs = [
    "I feel really anxious",
    "What should I eat for breakfast?",
    "I can't sleep well at night",
    "I feel like crying",
    "Any tips to reduce stress?",
    "I want to lose weight",
]


test_inference(pipeline, sample_inputs)


#Save Test Inputs/Outputs
print("Saving test predictions to predictions.csv...")
pred_df = pd.DataFrame({
    "User Input": X_test,
    "Predicted Response": y_pred,
    "Actual Response": y_test
})

pred_df.to_csv("predictions.csv", index=False)
print("✅ Predictions saved to: predictions.csv")