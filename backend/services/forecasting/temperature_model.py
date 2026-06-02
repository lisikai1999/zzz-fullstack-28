import numpy as np
from scipy.optimize import curve_fit
from config import T_BASE_HEAT, T_BASE_COOL


class TemperatureModel:
    def __init__(self):
        self.alpha = 25.0
        self.beta = 30.0
        self.gamma = 1.3

    def fit(self, temperatures: np.ndarray, residuals: np.ndarray):
        hdd = np.maximum(0, T_BASE_HEAT - temperatures)
        cdd = np.maximum(0, temperatures - T_BASE_COOL)

        try:
            def model(x, alpha, beta, gamma):
                h, c = x
                return alpha * h + beta * np.power(c + 0.01, gamma)

            popt, _ = curve_fit(
                model, (hdd, cdd), residuals,
                p0=[self.alpha, self.beta, self.gamma],
                maxfev=5000, bounds=([0, 0, 1.0], [200, 200, 2.5])
            )
            self.alpha, self.beta, self.gamma = popt
        except (RuntimeError, ValueError):
            pass

    def predict(self, temperatures: np.ndarray) -> np.ndarray:
        hdd = np.maximum(0, T_BASE_HEAT - temperatures)
        cdd = np.maximum(0, temperatures - T_BASE_COOL)
        return self.alpha * hdd + self.beta * np.power(cdd + 0.01, self.gamma)
