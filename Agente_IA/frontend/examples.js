// Respuestas de ejemplo para ver cada tipo de resultado sin escribir nada ni gastar tokens.
// No se envían al API ni se guardan en el historial. Los productos y precios son ilustrativos.

export const EXAMPLES = [
  {
    id: "recomendacion",
    titulo: "Recomendación con productos",
    descripcion: "Tarjetas con imagen, precio y motivo",
    pregunta: "Busco audífonos inalámbricos cómodos para jugar en Xbox. Tengo 1500 pesos.",
    respuesta: `Con 1500 pesos puedes conseguir unos audífonos inalámbricos cómodos, siempre que tengan compatibilidad oficial con Xbox.

### Qué buscar
- **Compatibilidad declarada con Xbox:** el Bluetooth genérico no funciona directo en la consola.
- **Almohadillas de espuma suave** y diadema acolchada para sesiones largas.
- **Batería de al menos 15 horas** para no cargarlos a diario.

### Mi recomendación
Elige los **inalámbricos para consola**: entran en tu presupuesto y la ficha confirma que funcionan con Xbox. Si quieres ahorrar, los de cable 3.5 mm se conectan al control y cuestan casi la mitad.

### Antes de comprar
- Revisa que el empaque diga "Designed for Xbox".
- Confirma el precio en la tienda: puede cambiar.`,
    payload: {
      agents_used: ["coordinador", "buscador", "recomendador"],
      tools_used: ["analizar_peticion", "buscar_productos", "filtrar_presupuesto", "obtener_resenas"],
      recommendations: [
        {
          nombre: "Audífonos inalámbricos para consola",
          marca: "Marca de ejemplo",
          tipo: "audifonos",
          precio: 1399,
          moneda: "MXN",
          motivo: "Entran en el presupuesto y la ficha declara compatibilidad con Xbox.",
          caracteristicas: ["Inalámbricos 2.4 GHz", "Compatibles con Xbox", "15 h de batería"],
          puntuacion: 0.88,
          sentimiento: "positivo",
          es_ejemplo: true,
        },
        {
          nombre: "Audífonos con cable 3.5 mm",
          marca: "Marca de ejemplo",
          tipo: "audifonos",
          precio: 799,
          moneda: "MXN",
          motivo: "Opción económica que funciona en cualquier control con entrada de 3.5 mm.",
          caracteristicas: ["Cable 3.5 mm", "Micrófono desmontable"],
          puntuacion: 0.72,
          sentimiento: "neutral",
          es_ejemplo: true,
        },
      ],
    },
  },
  {
    id: "comparacion",
    titulo: "Comparación lado a lado",
    descripcion: "Tabla con criterios y ganador",
    pregunta: "Compara un teclado mecánico silencioso con uno de membrana para programar.",
    respuesta: `Los dos son silenciosos, pero se sienten muy distintos al escribir muchas horas.

### Diferencias clave
- **Sensación:** el mecánico táctil marca cada pulsación; la membrana es más blanda.
- **Durabilidad:** los switches mecánicos duran varias veces más.
- **Precio:** la membrana cuesta menos de la mitad.

### Mi recomendación
Para programar todos los días conviene el **mecánico silencioso**: escribes con menos esfuerzo y te durará años. La membrana tiene sentido solo si el presupuesto es lo primero.`,
    payload: {
      agents_used: ["coordinador", "buscador", "comparador"],
      tools_used: ["analizar_peticion", "buscar_productos", "comparar_productos"],
      comparison: {
        criterios: ["Switches", "Ruido", "Formato", "Conexión", "Durabilidad"],
        productos: [
          {
            id: "mecanico",
            nombre: "Teclado mecánico silencioso",
            precio: 1690,
            moneda: "MXN",
            valores: { Switches: "Táctiles silenciosos", Ruido: "Bajo", Formato: "TKL", Conexión: "USB-C", Durabilidad: "50 millones de pulsaciones" },
          },
          {
            id: "membrana",
            nombre: "Teclado de membrana compacto",
            precio: 650,
            moneda: "MXN",
            valores: { Switches: "Membrana", Ruido: "Muy bajo", Formato: "Compacto", Conexión: "Bluetooth", Durabilidad: "10 millones de pulsaciones" },
          },
        ],
        ganador_id: "mecanico",
        resumen: "Gana el mecánico por comodidad y durabilidad; la membrana solo si el precio es lo más importante.",
        es_ejemplo: true,
      },
    },
  },
  {
    id: "guia",
    titulo: "Guía de compra",
    descripcion: "Respuesta por secciones, sin catálogo",
    pregunta: "Ayúdame a elegir un monitor para diseño y trabajo, presupuesto 6000 pesos.",
    respuesta: `Para diseño importa más la fidelidad del color que la velocidad, y con 6000 pesos ya hay buenas opciones.

### Qué buscar
1. **Panel IPS**: colores consistentes desde cualquier ángulo.
2. **Resolución QHD (2560 × 1440)** en 27 pulgadas: más espacio para herramientas y texto nítido.
3. **Cobertura sRGB de 99 % o más**, idealmente calibrado de fábrica.
4. **Soporte ajustable** en altura, o compatibilidad VESA para un brazo.

### Lo que no necesitas
- 144 Hz o más: ayuda en juegos, no en diseño.
- HDR básico (HDR400): en este rango de precio casi no se nota.

### Mi recomendación
Busca un **27 pulgadas QHD IPS con 99 % sRGB**. Es el punto ideal para tu presupuesto y tu uso.

### Antes de comprar
Verifica en la ficha del fabricante la cobertura de color real y que incluya el cable que necesita tu computadora (HDMI, DisplayPort o USB-C).`,
    payload: {
      agents_used: ["coordinador", "recomendador"],
      tools_used: ["analizar_peticion"],
    },
  },
  {
    id: "compatibilidad",
    titulo: "Revisión de compatibilidad",
    descripcion: "Usa la tool y advierte restricciones",
    pregunta: "¿Unos audífonos Bluetooth genéricos funcionan en Xbox Series S?",
    respuesta: `No directamente: Xbox no acepta audio por Bluetooth genérico.

### Por qué
Xbox usa su propio protocolo inalámbrico (Xbox Wireless). Los audífonos Bluetooth comunes no aparecen al buscarlos desde la consola.

### Qué sí funciona
- **Audífonos con licencia "Designed for Xbox"**, que se conectan sin adaptador.
- **Conexión por cable 3.5 mm** al control.
- **Un adaptador** que el fabricante declare compatible con Xbox.

### Mi recomendación
Si ya tienes los Bluetooth, úsalos con cable al control. Si vas a comprar, elige unos con compatibilidad oficial.`,
    payload: {
      agents_used: ["coordinador"],
      tools_used: ["analizar_peticion", "verificar_compatibilidad"],
    },
  },
  {
    id: "faltan-datos",
    titulo: "Faltan datos",
    descripcion: "Orienta y pregunta lo necesario",
    pregunta: "Quiero una webcam.",
    respuesta: `Con gusto. Te dejo una primera orientación y dos preguntas para afinarla.

### Para la mayoría de los casos
- **1080p a 30 fps** basta para videollamadas y clases.
- **Enfoque automático** y buen manejo de poca luz.
- **Micrófono integrado** solo si no usas audífonos con micrófono.

### Para recomendarte algo concreto
1. ¿La usarás para videollamadas, para streaming o para ambas?
2. ¿Cuánto quieres gastar aproximadamente?`,
    payload: {
      agents_used: ["coordinador"],
      tools_used: ["analizar_peticion"],
    },
  },
  {
    id: "fuera-de-tema",
    titulo: "Pregunta fuera de tema",
    descripcion: "Se mantiene en periféricos",
    pregunta: "Explícame cómo cocinar una pizza.",
    respuesta: `Solo puedo ayudarte con la compra y elección de periféricos, como audífonos, teclados, ratones, monitores, webcams, micrófonos o controles.

Retomemos ese tema: ¿qué periférico buscas, para qué lo usarás y cuál es tu presupuesto?`,
    payload: { agents_used: [], tools_used: [] },
  },
];
