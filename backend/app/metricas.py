"""Cifras del negocio para el administrador. Todo sale de la base y se filtra por negocio."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.modelos import CitaDB, ConversacionDB


def resumen(fabrica: sessionmaker[Session], slug: str, hoy: date) -> dict:
    primer_dia = hoy.replace(day=1)
    siguiente_mes = (primer_dia + timedelta(days=32)).replace(day=1)
    en_el_mes = (CitaDB.fecha >= primer_dia, CitaDB.fecha < siguiente_mes)
    inicio_mes = datetime(hoy.year, hoy.month, 1, tzinfo=UTC)
    dias = [hoy + timedelta(days=i) for i in range(7)]

    def contar(sesion: Session, *condiciones) -> int:
        return sesion.scalar(select(func.count()).select_from(CitaDB).where(*condiciones)) or 0

    en_el_negocio = CitaDB.negocio_slug == slug
    vigente = CitaDB.estado != "cancelada"
    with fabrica() as sesion:
        por_dia = dict(
            sesion.execute(
                select(CitaDB.fecha, func.count())
                .where(en_el_negocio, vigente, CitaDB.fecha.in_(dias))
                .group_by(CitaDB.fecha)
            ).all()
        )
        conv_negocio = ConversacionDB.negocio_slug == slug

        def contar_conversaciones(*condiciones) -> int:
            return (
                sesion.scalar(
                    select(func.count())
                    .select_from(ConversacionDB)
                    .where(conv_negocio, *condiciones)
                )
                or 0
            )

        del_mes = contar_conversaciones(ConversacionDB.creada_en >= inicio_mes)
        derivadas = contar_conversaciones(
            ConversacionDB.creada_en >= inicio_mes, ConversacionDB.derivada_en.is_not(None)
        )
        return {
            "citas": {
                "proximos_7_dias": sum(por_dia.values()),
                "por_confirmar": contar(
                    sesion, en_el_negocio, CitaDB.estado == "por_confirmar", CitaDB.fecha >= hoy
                ),
                "este_mes": contar(sesion, en_el_negocio, vigente, *en_el_mes),
                "canceladas_este_mes": contar(
                    sesion,
                    en_el_negocio,
                    CitaDB.estado == "cancelada",
                    *en_el_mes,
                ),
                "por_dia": [{"fecha": d.isoformat(), "total": por_dia.get(d, 0)} for d in dias],
            },
            "conversaciones": {
                "este_mes": del_mes,
                "derivadas_este_mes": derivadas,
                "resueltas_solo_por_el_asistente": del_mes - derivadas,
                "en_espera": contar_conversaciones(ConversacionDB.estado == "derivada"),
            },
        }
