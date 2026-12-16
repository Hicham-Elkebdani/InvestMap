from sqlalchemy import Boolean, Column, Float, case
from sqlalchemy.ext.hybrid import hybrid_property


class Funding:
    """Le montant historique est obligatoire en base, le booléen distingue une saisie à zéro."""
    _amount = Column("target_amount_dh", Float, nullable=False, default=0.0)
    amount_unknown = Column(Boolean, nullable=False, default=True)

    @hybrid_property
    def target_amount_dh(self):
        return None if self.amount_unknown else self._amount

    @target_amount_dh.setter
    def target_amount_dh(self, value):
        self.amount_unknown = value is None
        self._amount = 0 if value is None else value

    @target_amount_dh.expression
    def target_amount_dh(cls):
        return case((cls.amount_unknown, None), else_=cls._amount)
