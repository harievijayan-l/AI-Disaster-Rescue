"""Scikit-learn preprocessing pipeline, candidate classifiers, and stratified splitting."""

from dataclasses import dataclass

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from app.intelligence.ml.features import (
    CATEGORICAL_HIGH_CARD,
    CATEGORICAL_LOW_CARD,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    build_feature_matrix,
)

RANDOM_STATE = 42


@dataclass(frozen=True)
class StratifiedDataSplits:
    """Strictly disjoint 60/20/20 stratified train, validation, and held-out test splits."""

    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_train_val: pd.DataFrame
    y_train_val: pd.Series
    X_test: pd.DataFrame
    y_test: pd.Series
    split_event_ids: dict[str, set[str]]


def build_preprocessor() -> ColumnTransformer:
    """Build leak-free ColumnTransformer fit strictly on training folds."""
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    low_card_cat_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    high_card_cat_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="UNK")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    min_frequency=15,
                    sparse_output=False,
                ),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, NUMERIC_FEATURES),
            ("cat_low", low_card_cat_pipeline, CATEGORICAL_LOW_CARD),
            ("cat_iso", high_card_cat_pipeline, CATEGORICAL_HIGH_CARD),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )


def build_candidate_models(random_state: int = RANDOM_STATE) -> dict[str, object]:
    """Instantiate the three required classifiers with imbalance-aware class weights."""
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=1500,
            class_weight="balanced",
            random_state=random_state,
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=8,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=random_state,
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=300,
            max_depth=14,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=1,
        ),
    }


def create_stratified_splits(
    cleaned_df: pd.DataFrame,
    *,
    random_state: int = RANDOM_STATE,
    test_size: float = 0.20,
    val_fraction_of_train_val: float = 0.25,
) -> StratifiedDataSplits:
    """Split unique disaster events into stratified 60% train / 20% val / 20% test partitions."""
    valid_df = cleaned_df.dropna(subset=[TARGET_COLUMN]).copy().reset_index(drop=True)
    X_all = build_feature_matrix(valid_df)
    y_all = valid_df[TARGET_COLUMN].astype(str).str.upper().str.strip()
    event_keys = (
        valid_df["eventtype"].astype(str) + ":" + valid_df["eventid"].astype(str)
        if {"eventtype", "eventid"}.issubset(valid_df.columns)
        else valid_df.index.astype(str)
    )

    idx_all = valid_df.index
    idx_train_val, idx_test = train_test_split(
        idx_all,
        test_size=test_size,
        stratify=y_all,
        random_state=random_state,
    )
    idx_train, idx_val = train_test_split(
        idx_train_val,
        test_size=val_fraction_of_train_val,
        stratify=y_all.loc[idx_train_val],
        random_state=random_state,
    )

    train_ids = set(event_keys.loc[idx_train])
    val_ids = set(event_keys.loc[idx_val])
    test_ids = set(event_keys.loc[idx_test])
    if (train_ids & val_ids) or (train_ids & test_ids) or (val_ids & test_ids):
        raise RuntimeError("Data leakage detected: overlapping event IDs across train/val/test splits!")

    return StratifiedDataSplits(
        X_train=X_all.loc[idx_train].reset_index(drop=True),
        y_train=y_all.loc[idx_train].reset_index(drop=True),
        X_val=X_all.loc[idx_val].reset_index(drop=True),
        y_val=y_all.loc[idx_val].reset_index(drop=True),
        X_train_val=X_all.loc[idx_train_val].reset_index(drop=True),
        y_train_val=y_all.loc[idx_train_val].reset_index(drop=True),
        X_test=X_all.loc[idx_test].reset_index(drop=True),
        y_test=y_all.loc[idx_test].reset_index(drop=True),
        split_event_ids={"train": train_ids, "val": val_ids, "test": test_ids},
    )
