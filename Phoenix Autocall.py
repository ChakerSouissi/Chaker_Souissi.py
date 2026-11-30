import numpy as np


def pricer_phoenix(
    S0=100.0,            # spot du sous-jacent
    r=0.03,              # taux sans risque (annuel, continu)
    q=0.02,              # rendement du dividende
    sigma=0.20,          # volatilité
    T=5.0,               # maturité en années
    n_obs=20,            # nombre de dates d'observation (20 = trimestriel sur 5 ans)
    coupon=0.02,         # coupon par période (2 % par trimestre = 8 % par an)
    barriere_coupon=0.70,
    barriere_rappel=1.00,
    barriere_capital=0.60,
    memoire=True,        # effet mémoire sur les coupons
    n_sims=200000,
    seed=42,
):
    rng = np.random.default_rng(seed)
    dt = T / n_obs
    dates = dt * np.arange(1, n_obs + 1)

    # 1) Simulation du sous-jacent, seulement aux dates d'observation (GBM exact)
    Z = rng.standard_normal((n_sims, n_obs))
    log_rend = (r - q - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * Z
    perf = np.exp(np.cumsum(log_rend, axis=1))      # S_t / S0

    # 2) Calcul des flux, date par date, pour toutes les simulations en même temps
    vivant = np.ones(n_sims, dtype=bool)            # produit pas encore rappelé
    coupons_manques = np.zeros(n_sims)
    valeur = np.zeros(n_sims)                       # somme des flux actualisés
    date_sortie = np.full(n_sims, T)

    for i in range(n_obs):
        p = perf[:, i]
        actu = np.exp(-r * dates[i])

        # Coupon
        paye = vivant & (p >= barriere_coupon)
        if memoire:
            valeur[paye] += coupon * (1 + coupons_manques[paye]) * actu
            coupons_manques[paye] = 0
            coupons_manques[vivant & ~paye] += 1
        else:
            valeur[paye] += coupon * actu

        # Dernière date : remboursement du capital
        if i == n_obs - 1:
            rembourse = np.where(p >= barriere_capital, 1.0, p)
            valeur[vivant] += rembourse[vivant] * actu
            break

        # Rappel anticipé
        rappel = vivant & (p >= barriere_rappel)
        valeur[rappel] += 1.0 * actu
        date_sortie[rappel] = dates[i]
        vivant &= ~rappel

    prix = valeur.mean()
    erreur = valeur.std() / np.sqrt(n_sims)
    perte_capital = np.mean(vivant & (perf[:, -1] < barriere_capital))

    return {
        "prix (% nominal)": 100 * prix,
        "intervalle 95 %": (round(100 * (prix - 1.96 * erreur), 2), round(100 * (prix + 1.96 * erreur), 2)),
        "proba rappel anticipé": 1 - vivant.mean(),
        "proba perte en capital": perte_capital,
        "durée de vie moyenne (ans)": date_sortie.mean(),
    }


if __name__ == "__main__":
    res = pricer_phoenix()
    for k, v in res.items():
        print(f"{k:30s} {v}")

    # Sensibilité à la volatilité : un Phoenix vaut moins quand la vol monte
    print("\nVol   Prix")
    for vol in [0.10, 0.15, 0.20, 0.25, 0.30]:
        print(f"{vol:.2f}  {pricer_phoenix(sigma=vol)['prix (% nominal)']:.2f}")
