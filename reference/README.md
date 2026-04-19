# Bayesian LSTM for Household Energy Forecasting

A probabilistic time-series prediction model combining **Bayesian Neural Networks (BNN)** using variational inference with **Monte Carlo Dropout** for comprehensive uncertainty quantification in household energy demand forecasting.

## 🎯 Key Features

- **Bayesian Neural Networks**: Variational inference for epistemic (model) uncertainty
- **Monte Carlo Dropout**: Residual epistemic uncertainty capture
- **Aleatoric Uncertainty**: Probabilistic output layers for data uncertainty
- **Uncertainty Decomposition**: Separate epistemic and aleatoric components
- **Well-Calibrated**: Uncertainty increases under unusual patterns (OOD detection)

## 📋 Requirements

See `requirements.txt` for full list. Key dependencies:
- TensorFlow >= 2.13.0
- TensorFlow Probability >= 0.21.0
- NumPy, Pandas, Scikit-learn
- Matplotlib, Seaborn

Install with:
```bash
pip install -r requirements.txt
```

## 🚀 Quick Start

### 1. Train the Model

```bash
python train_bayesian_lstm.py
```

This will:
- Load and preprocess the energy dataset
- Create time-series sequences
- Train the Bayesian LSTM model
- Evaluate on test set
- Generate visualizations

### 2. Analyze Uncertainty Under Unusual Patterns

```bash
python uncertainty_analysis_example.py
```

This demonstrates how uncertainty increases when encountering:
- Sudden power spikes
- Anomalous appliance combinations
- Extreme temperature patterns
- Sensor failures

## 📁 Project Structure

```
.
├── bayesian_lstm_model.py          # Core model implementation
├── train_bayesian_lstm.py          # Training script
├── uncertainty_analysis_example.py  # Uncertainty analysis examples
├── CONCEPTUAL_EXPLANATION.md        # Detailed theoretical explanation
├── EDGE_FOG_CLOUD_INTEGRATION.md   # Architecture integration guide
├── requirements.txt                 # Python dependencies
├── README.md                        # This file
└── home_energy_synthetic_dataset_10k.csv  # Dataset
```

## 🏗️ Model Architecture

```
Input (Multivariate Time-Series)
    ↓
LSTM Layer 1 (64 units)
    ↓
Variational Dense Layer 1 (Epistemic Uncertainty)
    ↓
MC Dropout Layer 1 (Residual Epistemic Uncertainty)
    ↓
LSTM Layer 2 (32 units)
    ↓
Variational Dense Layer 2 (Epistemic Uncertainty)
    ↓
MC Dropout Layer 2 (Residual Epistemic Uncertainty)
    ↓
Dense Layer (2 units: mean, log-variance)
    ↓
Probabilistic Output (Normal Distribution)
```

## 📊 Uncertainty Types

### Epistemic Uncertainty (Model Uncertainty)
- **Source**: Limited training data, model capacity
- **Captured by**: Variational weight distributions + MC Dropout
- **Property**: Reducible with more data

### Aleatoric Uncertainty (Data Uncertainty)
- **Source**: Inherent noise in data-generating process
- **Captured by**: Probabilistic output layer variance
- **Property**: Irreducible

## 🔬 Why BNN + MC Dropout?

**They are NOT redundant!** They capture complementary aspects:

1. **BNN**: Weight-level epistemic uncertainty via variational distributions
2. **MC Dropout**: Activation-level residual epistemic uncertainty via masking
3. **Together**: More robust and complete uncertainty quantification

See `CONCEPTUAL_EXPLANATION.md` for detailed theoretical justification.

## 📈 Results

The model provides:
- **Predictive Mean**: Point forecast of future power consumption
- **Epistemic Uncertainty**: Model confidence (increases under OOD data)
- **Aleatoric Uncertainty**: Data noise level
- **Credible Intervals**: 95% prediction intervals

## 🌐 Edge-Fog-Cloud Integration

This model fits into a hierarchical architecture:

- **Edge (ESP32)**: TinyML anomaly detection (<50KB model)
- **Fog (Edge Servers)**: Compressed forecasting (5-10MB model)
- **Cloud (Servers)**: Full Bayesian LSTM (50-100MB model)

See `EDGE_FOG_CLOUD_INTEGRATION.md` for complete architecture details.

## 📚 Documentation

- **`CONCEPTUAL_EXPLANATION.md`**: Exam-ready theoretical explanation
  - Uncertainty types (epistemic vs aleatoric)
  - Variational inference
  - MC Dropout justification
  - Mathematical formulations
  
- **`EDGE_FOG_CLOUD_INTEGRATION.md`**: Architecture integration guide
  - Layer responsibilities
  - Data flow
  - Model deployment strategy
  - Integration examples

## 🎓 Academic Use

This implementation is suitable for:
- Final-year engineering capstone projects
- Early-stage research projects
- Viva/thesis defense preparation
- Learning Bayesian deep learning

The code and documentation follow academic standards with:
- Clear theoretical explanations
- Proper uncertainty decomposition
- Well-calibrated probabilistic outputs
- Comprehensive documentation

## 🔍 Key Concepts Explained

### Variational Inference
Approximates intractable posterior `p(w|D)` with variational distribution `q(w|θ)` by minimizing KL divergence.

### MC Dropout
Keeps dropout active during inference and samples multiple times to estimate epistemic uncertainty.

### Uncertainty Decomposition
```
Total Uncertainty = Epistemic + Aleatoric
                 = (BNN + MC Dropout) + Probabilistic Output
```

## 📝 Citation

If you use this code in your research, please cite:

```bibtex
@software{bayesian_lstm_energy,
  title={Bayesian LSTM for Household Energy Forecasting},
  author={Your Name},
  year={2024},
  url={https://github.com/yourusername/bayesian-lstm-energy}
}
```

## 📄 License

[Specify your license here]

## 🤝 Contributing

Contributions welcome! Please open an issue or submit a pull request.

## 📧 Contact

[Your contact information]

---

**Built with TensorFlow and TensorFlow Probability**

