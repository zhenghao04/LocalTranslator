from transformers import T5ForConditionalGeneration, T5Tokenizer

from translator.config import MODEL_NAME, MODEL_PATH


def main() -> None:
    MODEL_PATH.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {MODEL_NAME} to {MODEL_PATH} ...")

    model = T5ForConditionalGeneration.from_pretrained(MODEL_NAME)
    tokenizer = T5Tokenizer.from_pretrained(MODEL_NAME)

    model.save_pretrained(MODEL_PATH)
    tokenizer.save_pretrained(MODEL_PATH)
    print("Model download complete.")


if __name__ == "__main__":
    main()
