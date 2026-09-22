from app.utils.brazil_boundary import is_within_brazil_bbox, validate_point_in_brazil


def test_ponto_dentro_do_brasil_bbox():
    # Brasília
    assert is_within_brazil_bbox(-15.79, -47.88) is True


def test_ponto_fora_do_brasil_bbox():
    # Buenos Aires, Argentina
    assert is_within_brazil_bbox(-34.60, -58.38) is False


def test_ponto_claramente_fora_rejeitado_na_validacao_completa():
    resultado = validate_point_in_brazil(-34.60, -58.38)
    assert resultado["is_valid"] is False


def test_ponto_dentro_da_bbox_e_validado():
    resultado = validate_point_in_brazil(-15.79, -47.88)
    assert resultado["is_valid"] is True
    assert resultado["method"] in ("official_polygon", "bbox_only")
