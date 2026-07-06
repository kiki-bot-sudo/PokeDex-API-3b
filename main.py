from fastapi import FastAPI, HTTPException, status, Header
from pydantic import BaseModel
from typing import List, Optional
import os
import json
import requests
import random

from urllib3 import response

# ============================================================================
# INICIALIZACION
# ============================================================================

app = FastAPI(title="PokeDex API de Enrique")

# ============================================================================
# CONSTANTES
# ============================================================================

ARCHIVO_DB = "pokedex.json"
CLAVE_SECRETA = "123"
POKEMON_INICIALES = [1, 4, 7]

# ============================================================================
# MODELOS PYDANTIC
# ============================================================================

class Pokemon(BaseModel):
    id: int
    nombre: str
    tipo: List[str]
    nivel: int
    habilidad: str
    movimientos: List[str]
    ataque: int
    defensa: int


class PokemonParcial(BaseModel):
    id: int | None = None
    nombre: str | None = None
    tipo: List[str] | None = None
    nivel: int | None = None
    habilidad: str | None = None
    movimientos: List[str] | None = None
    ataque: int | None = None
    defensa: int | None = None

# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def cargar_pokedex() -> dict:
    """Devuelve la Pokedex en un diccionario de Python"""
    if not os.path.exists(ARCHIVO_DB):
        return {}

    with open(ARCHIVO_DB, "r", encoding="utf-8") as f:
        datos_texto = json.load(f)
        return {int(k): v for k, v in datos_texto.items()}


def guardar_pokedex(pokedex_actualizada: dict):
    """Guarda la pokedex en un archivo JSON plano"""
    with open(ARCHIVO_DB, "w", encoding="utf-8") as f:
        json.dump(pokedex_actualizada, f, ensure_ascii=False, indent=4)

# ============================================================================
# ENDPOINTS GET
# ============================================================================

@app.get("/")
def leer_raiz():
    return {"mensaje": "Bienvenido a la PokeDex API, Mi nombre es Enrique Zavala y mi pokemon favorito es pikachu"}


@app.get("/pokemon/{pokemon_id}")
def obtener_por_id(pokemon_id: int):
    pokedex = cargar_pokedex()
    if pokemon_id not in pokedex:
        raise HTTPException(status_code=404, detail=f"¡El pokemon con el id #{pokemon_id} no existe en esta region!")
    return pokedex[pokemon_id]


@app.get("/pokemons")
def obtener_todos_los_pokemon(
        tipo: str = None,
        habilidad: str = None,
        limit: int = 5,
        offset: int = 0
):
    pokedex_real = cargar_pokedex()
    resultados = pokedex_real

    # --- CAPA 1: REGLAS DE NEGOCIO ---

    if tipo:
        tipo_existe = any(tipo.capitalize() in p["tipo"] for p in pokedex_real.values())
        if not tipo_existe:
            raise HTTPException(
                status_code=404,
                detail=f"No existe ningún Pokémon de tipo {tipo.capitalize()} en la PokéDex..."
            )
        resultados = {id: p for id, p in resultados.items() if tipo.capitalize() in p["tipo"]}

    if habilidad:
        hab_existe = any(habilidad.lower() == p["habilidad"].lower() for p in pokedex_real.values())
        if not hab_existe:
            raise HTTPException(
                status_code=404,
                detail=f"No existe ningún Pokémon con la habilidad '{habilidad}' en la PokéDex..."
            )
        resultados = {id: p for id, p in resultados.items() if habilidad.lower() == p["habilidad"].lower()}

    if not resultados:
        mensaje_error = "No se encontraron Pokémon"
        if tipo:
            mensaje_error += f" de tipo {tipo.capitalize()}"
        if habilidad:
            mensaje_error += f" con la habilidad '{habilidad}'"
        raise HTTPException(
            status_code=404,
            detail=f"{mensaje_error} en la PokéDex..."
        )

    # --- CAPA 2: PAGINACION ---
    pokedex_a_lista = list(resultados.items())
    resultados_paginados = dict(pokedex_a_lista[offset: offset + limit])

    return{
        "total_coincidencias": len(resultados),
        "Limit_pagina": limit,
        "desplazamiento": offset,
        "resultaados": resultados_paginados
    }


@app.get("/pokemons/catalogo")
def obtener_catalogo(page: int = 1, size: int = 3):
    # --- VALIDACION DE ENTRADAS ---
    if page <= 0 or size <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Los valores de pagina y tamano deben ser mayores a cero."
        )

    pokedex_real = cargar_pokedex()

    # --- CALCULO MATEMATICO ---
    indice_inicio = (page - 1) * size
    indice_fin = indice_inicio + size

    pokedex_a_lista = list(pokedex_real.items())
    resultados_paginados = dict(pokedex_a_lista[indice_inicio:indice_fin])

    # --- METADATOS PARA EL FRONTEND ---
    return {
        "pagina_actual": page,
        "tamano_pagina": size,
        "resultado": resultados_paginados
    }

# ============================================================================
# ENDPOINTS POST
# ============================================================================

@app.post("/pokemons", status_code=status.HTTP_201_CREATED)
def registrar_nuevo_pokemon(nuevo_pokemon: Pokemon, x_api_key: Optional[str] = Header(None)):

    if x_api_key != CLAVE_SECRETA:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acceso denegado para registrar pokemon"
        )
    nuevo_id = nuevo_pokemon.id
    pokedex_local = cargar_pokedex()

    if nuevo_id in pokedex_local:
        raise HTTPException(
            status_code=status.HTTP_200_OK,
            detail=f"¡Ya existe un Pokemon registrado con el ID#{nuevo_id}¡Se trataa de {pokedex_local[nuevo_id]['nombre']}"
        )

    pokedex_local[nuevo_id] = nuevo_pokemon.model_dump(exclude={"id"})
    guardar_pokedex(pokedex_local)

    return {
        "mensaje": f"¡Ya esta! El Pokemon con el ID#{nuevo_id} ha sido añadido a la Pokedex exitosamente",
        "datos": pokedex_local[nuevo_id]
    }

# ============================================================================
# ENDPOINTS PUT
# ============================================================================

@app.put("/pokemons/{pokemon_id}")
def actualizar_pokemon_completo(pokemon_id: int, pokemon_actualizados: Pokemon):
    pokedex_local = cargar_pokedex()
    if pokemon_id not in pokedex_local:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe ningun Pokemon con el ID#{pokemon_id} en la PokeDex!"
        )

    pokedex_local[pokemon_id] = pokemon_actualizados.model_dump()
    guardar_pokedex(pokedex_local)

    return{
        "mensaje": "Remplazo total completaado con exito",
        "datos": pokedex_local[pokemon_id]
    }

# ============================================================================
# ENDPOINTS PATCH
# ============================================================================

@app.patch("/pokemons/{pokemon_id}")
def actualizar_pokemon_parcial(pokemon_id: int, datos_actializados: PokemonParcial):
    pokedex_local = cargar_pokedex()
    if pokemon_id not in pokedex_local:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe ningun Pokemon con el ID#{pokemon_id} en la PokeDex!"
        )

    datos_a_actualizar = datos_actializados.model_dump(exclude_unset=True)

    for llave, valor in datos_a_actualizar.items():
        pokedex_local[pokemon_id][llave] = valor

    guardar_pokedex(pokedex_local)

    return{
        "mensaje": "Actualizacion parcial exitosa.",
        "datos": pokedex_local[pokemon_id]
    }

# ============================================================================
# ENDPOINTS DELETE
# ============================================================================

@app.delete("/pokemons/{pokemon_id}")
def liberar_pokemon(pokemon_id: int, x_api_key: Optional[str] = Header(None)):
    pokedex_local = cargar_pokedex()
    if pokemon_id not in pokedex_local:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe ningun Pokemon con el ID#{pokemon_id} en la PokeDex!"
        )

    if x_api_key != CLAVE_SECRETA:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail= "Acceso denegado para liberar pokemon"
        )

    if pokemon_id in POKEMON_INICIALES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"¡{pokedex_local[pokemon_id]['nombre']} es un Pokemon inicial y no puede ser liberado!"
        )

    pokemon_liberado = pokedex_local.pop(pokemon_id)
    guardar_pokedex(pokedex_local)
    nombre = pokemon_liberado['nombre']

    return{
        "mensaje": f"¡Adios, {nombre}! Pokemon liberado exitosamente"
    }

# Endpoint para consultar informacion desde internet
@app.get("/investigar/{nombre}", response_model=Pokemon)
def investigar_pokemon_externo(nombre: str):
    # 1. Armar la URL apuntando al servidor extertno (PokeAPI.co)

    url_externa = f"https://pokeapi.co/api/v2/pokemon/{nombre.lower()}"

    # 2. Nuestro servidor hace una llamada GET hacia internet
    respuesta = requests.get(url_externa)

    # 3. Verificar si el servidor externo NO devolvio un 200
    if respuesta.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No hay informacion de {nombre.capitalize()} en la PokeAPI"
        )

    # 4. Convertir la respuesta cruda (raw) de internet a un diccionario de Python
    datos = respuesta.json()


    #para que no existan conflictos con tipos
    lista_de_tipos = []
    for t in datos["types"]:
        nombre_tipo = t["type"]["name"]
        lista_de_tipos.append(nombre_tipo)

    lista_de_movimientos = []
    #movimientos
    for t in datos["moves"]:
        nombre_movimientos = t["move"]["name"]
        lista_de_movimientos.append(nombre_movimientos)


    # 5. Transformacion: Extratemos SOLÓ lo que queremos del json Papá
    resumen = {
        "id": datos["id"],
        "nombre": datos["name"],
        "tipo": lista_de_tipos,
        "nivel": random.randint(1,100),
        "habilidad": datos["abilities"][0]["ability"]["name"],
        "movimientos": lista_de_movimientos[:4],
        "ataque": datos["stats"][1]["base_stat"],
        "defensa": datos["stats"][2]["base_stat"]
    }

    return resumen

