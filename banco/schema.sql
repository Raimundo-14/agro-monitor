-- ------------------------------------------------------------
-- 2. Extensões
-- ------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ------------------------------------------------------------
-- 3. Usuário da aplicação (permissão mínima)
--    Troque 'a27d48cab55f470560b150c4c09b3ff6' antes de rodar.
-- ------------------------------------------------------------
CREATE USER agro_app WITH PASSWORD 'a27d48cab55f470560b150c4c09b3ff6';
GRANT CONNECT ON DATABASE agro TO agro_app;
GRANT USAGE   ON SCHEMA public TO agro_app;

-- ============================================================
-- TABELA: culturas
-- ============================================================
CREATE TABLE culturas (
    id    SERIAL PRIMARY KEY,
    nome  TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL,
    tipo  TEXT NOT NULL,
    ativo BOOLEAN DEFAULT TRUE
);

INSERT INTO culturas (nome, label, tipo) VALUES
-- Lavouras temporárias
('milho',           'Milho',                   'temporaria'),
('soja',            'Soja',                    'temporaria'),
('feijao_carioca',  'Feijão Carioca',          'temporaria'),
('feijao_caupi',    'Feijão Caupi (de corda)', 'temporaria'),
('arroz',           'Arroz',                   'temporaria'),
('trigo',           'Trigo',                   'temporaria'),
('algodao',         'Algodão',                 'temporaria'),
('cevada',          'Cevada',                  'temporaria'),
('girassol',        'Girassol',                'temporaria'),
('amendoim',        'Amendoim',                'temporaria'),
('sorgo',           'Sorgo',                   'temporaria'),
('aveia',           'Aveia',                   'temporaria'),
('centeio',         'Centeio',                 'temporaria'),
('canola',          'Canola',                  'temporaria'),
('gergelim',        'Gergelim',                'temporaria'),
('mamona',          'Mamona (Rícino)',          'temporaria'),
('batata',          'Batata',                  'temporaria'),
('batata_doce',     'Batata-doce',             'temporaria'),
('mandioca',        'Mandioca',                'temporaria'),
('inhame',          'Inhame',                  'temporaria'),
('cebola',          'Cebola',                  'temporaria'),
('alho',            'Alho',                    'temporaria'),
('tomate',          'Tomate',                  'temporaria'),
('pimentao',        'Pimentão',                'temporaria'),
('pimenta',         'Pimenta',                 'temporaria'),
('melancia',        'Melancia',                'temporaria'),
('melao',           'Melão',                   'temporaria'),
('abobora',         'Abóbora',                 'temporaria'),
('pepino',          'Pepino',                  'temporaria'),
('cenoura',         'Cenoura',                 'temporaria'),
('beterraba',       'Beterraba',               'temporaria'),
('repolho',         'Repolho',                 'temporaria'),
('alface',          'Alface',                  'temporaria'),
('couve',           'Couve',                   'temporaria'),
('espinafre',       'Espinafre',               'temporaria'),
('fumo',            'Fumo (Tabaco)',            'temporaria'),
('fava',            'Fava',                    'temporaria'),
('ervilha',         'Ervilha',                 'temporaria'),
('grao_de_bico',    'Grão-de-bico',            'temporaria'),
('quinoa',          'Quinoa',                  'temporaria'),
('linho',           'Linho',                   'temporaria'),
-- Lavouras permanentes
('cafe_arabica',    'Café Arábica',            'permanente'),
('cafe_robusta',    'Café Robusta (Canéfora)', 'permanente'),
('laranja',         'Laranja',                 'permanente'),
('limao',           'Limão',                   'permanente'),
('tangerina',       'Tangerina / Mexerica',    'permanente'),
('uva',             'Uva',                     'permanente'),
('banana',          'Banana',                  'permanente'),
('manga',           'Manga',                   'permanente'),
('mamao',           'Mamão',                   'permanente'),
('abacaxi',         'Abacaxi',                 'permanente'),
('coco',            'Coco-da-baía',            'permanente'),
('cacau',           'Cacau',                   'permanente'),
('dende',           'Dendê (Palma de óleo)',   'permanente'),
('seringueira',     'Seringueira (Borracha)',  'permanente'),
('sisal',           'Sisal',                   'permanente'),
('guarana',         'Guaraná',                 'permanente'),
('castanha_caju',   'Castanha de Caju',        'permanente'),
('castanha_para',   'Castanha-do-Pará',        'permanente'),
('goiaba',          'Goiaba',                  'permanente'),
('abacate',         'Abacate',                 'permanente'),
('maracuja',        'Maracujá',                'permanente'),
('acerola',         'Acerola',                 'permanente'),
('graviola',        'Graviola',                'permanente'),
('umbu',            'Umbu',                    'permanente'),
('pitanga',         'Pitanga',                 'permanente'),
('jabuticaba',      'Jabuticaba',              'permanente'),
('figo',            'Figo',                    'permanente'),
('maca',            'Maçã',                    'permanente'),
('pera',            'Pera',                    'permanente'),
('pessego',         'Pêssego',                 'permanente'),
('ameixa',          'Ameixa',                  'permanente'),
('kiwi',            'Kiwi',                    'permanente'),
('noz_pecan',       'Noz-pecã',                'permanente'),
('macadamia',       'Macadâmia',               'permanente'),
('azeitona',        'Azeitona (Oliveira)',      'permanente'),
('erva_mate',       'Erva-mate',               'permanente'),
('pinus',           'Pinus (Silvicultura)',     'permanente'),
('eucalipto',       'Eucalipto (Silvicultura)','permanente'),
-- Semi-perenes
('cana_acucar',     'Cana-de-açúcar',          'semi-perene');

-- ============================================================
-- TABELA: municipios
-- ============================================================
CREATE TABLE municipios (
    id      SERIAL PRIMARY KEY,
    nome    TEXT         NOT NULL,
    estado  CHAR(2)      NOT NULL,
    lat     NUMERIC(9,6) NOT NULL,
    lon     NUMERIC(9,6) NOT NULL,
    regiao  TEXT,
    ativo   BOOLEAN DEFAULT TRUE
);

CREATE INDEX ON municipios (estado);
CREATE INDEX ON municipios USING gin (nome gin_trgm_ops);

-- Nordeste — Pernambuco
INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Caruaru',                'PE', -8.2826, -35.9736, 'Nordeste'),
('Petrolina',              'PE', -9.3891, -40.5028, 'Nordeste'),
('Salgueiro',              'PE', -8.0725, -39.1269, 'Nordeste'),
('Araripina',              'PE', -7.5765, -40.4985, 'Nordeste'),
('Ouricuri',               'PE', -7.8800, -40.0810, 'Nordeste'),
('Serra Talhada',          'PE', -7.9861, -38.2950, 'Nordeste'),
('Garanhuns',              'PE', -8.8901, -36.4928, 'Nordeste'),
('Arcoverde',              'PE', -8.4185, -37.0548, 'Nordeste'),
('Surubim',                'PE', -7.8546, -35.7574, 'Nordeste'),
('Vitória de Santo Antão', 'PE', -8.1192, -35.2947, 'Nordeste');

INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Juazeiro',               'BA',-9.4144,  -40.5028, 'Nordeste'),
('Barreiras',              'BA',-12.1521, -44.9908, 'Nordeste'),
('Luis Eduardo Magalhães', 'BA',-12.0964, -45.7903, 'Nordeste'),
('Irecê',                  'BA',-11.3040, -41.8558, 'Nordeste'),
('Vitória da Conquista',   'BA',-14.8661, -40.8444, 'Nordeste'),
('Feira de Santana',       'BA',-12.2664, -38.9663, 'Nordeste'),
('Ibotirama',              'BA',-12.1800, -43.2150, 'Nordeste'),
('Bom Jesus da Lapa',      'BA',-13.2556, -43.4189, 'Nordeste'),
('Guanambi',               'BA',-14.2230, -42.7820, 'Nordeste'),
('Seabra',                 'BA',-12.4200, -41.7700, 'Nordeste');

INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Bom Jesus',              'PI', -9.0740, -44.3600, 'Nordeste'),
('Uruçuí',                 'PI', -7.2313, -44.5551, 'Nordeste'),
('Corrente',               'PI',-10.4360, -45.1640, 'Nordeste'),
('Teresina',               'PI', -5.0892, -42.8019, 'Nordeste'),
('Picos',                  'PI', -7.0773, -41.4672, 'Nordeste'),
('Floriano',               'PI', -6.7665, -43.0241, 'Nordeste');

INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Balsas',                 'MA', -7.5324, -46.0354, 'Nordeste'),
('Imperatriz',             'MA', -5.5253, -47.4916, 'Nordeste'),
('Chapadinha',             'MA', -3.7440, -43.3560, 'Nordeste'),
('São Raimundo das Mangabeiras','MA',-7.0200,-45.4840,'Nordeste'),
('Caxias',                 'MA', -4.8614, -43.3558, 'Nordeste');

INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Quixadá',                'CE', -4.9706, -39.0147, 'Nordeste'),
('Iguatu',                 'CE', -6.3592, -39.2986, 'Nordeste'),
('Sobral',                 'CE', -3.6883, -40.3497, 'Nordeste'),
('Juazeiro do Norte',      'CE', -7.2134, -39.3151, 'Nordeste'),
('Quixeramobim',           'CE', -5.1993, -39.2925, 'Nordeste'),
('Morada Nova',            'CE', -5.1042, -38.3733, 'Nordeste');

INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Mossoró',                'RN', -5.1878, -37.3443, 'Nordeste'),
('Açu',                    'RN', -5.5769, -36.9083, 'Nordeste'),
('Caicó',                  'RN', -6.4579, -37.0983, 'Nordeste'),
('Apodi',                  'RN', -5.6567, -37.7983, 'Nordeste'),
('Sousa',                  'PB', -6.7600, -38.2300, 'Nordeste'),
('Patos',                  'PB', -7.0239, -37.2789, 'Nordeste'),
('Cajazeiras',             'PB', -6.8917, -38.5558, 'Nordeste'),
('Campina Grande',         'PB', -7.2306, -35.8811, 'Nordeste'),
('Arapiraca',              'AL', -9.7525, -36.6614, 'Nordeste'),
('Palmeira dos Índios',    'AL', -9.4081, -36.6342, 'Nordeste'),
('Santana do Ipanema',     'AL', -9.3750, -37.2428, 'Nordeste'),
('Neópolis',               'SE',-10.3178, -36.5808, 'Nordeste'),
('Lagarto',                'SE',-10.9156, -37.6500, 'Nordeste'),
('Itabaiana',              'SE',-10.6842, -37.4253, 'Nordeste');

-- Centro-Oeste
INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Sorriso',                'MT',-12.5500, -55.7200, 'Centro-Oeste'),
('Lucas do Rio Verde',     'MT',-13.0560, -55.9050, 'Centro-Oeste'),
('Nova Mutum',             'MT',-13.8310, -56.0810, 'Centro-Oeste'),
('Campo Verde',            'MT',-15.5450, -55.1690, 'Centro-Oeste'),
('Sapezal',                'MT',-13.5310, -58.8160, 'Centro-Oeste'),
('Campo Novo do Parecis',  'MT',-13.6740, -57.8910, 'Centro-Oeste'),
('Diamantino',             'MT',-14.4080, -56.4440, 'Centro-Oeste'),
('Rondonópolis',           'MT',-16.4710, -54.6380, 'Centro-Oeste'),
('Primavera do Leste',     'MT',-15.5560, -54.2980, 'Centro-Oeste'),
('Querência',              'MT',-12.6100, -52.1960, 'Centro-Oeste'),
('Sinop',                  'MT',-11.8650, -55.5050, 'Centro-Oeste'),
('Tangará da Serra',       'MT',-14.6220, -57.4950, 'Centro-Oeste'),
('Dourados',               'MS',-22.2211, -54.8056, 'Centro-Oeste'),
('Maracaju',               'MS',-21.6139, -55.1681, 'Centro-Oeste'),
('São Gabriel do Oeste',   'MS',-19.3920, -54.5570, 'Centro-Oeste'),
('Rio Brilhante',          'MS',-21.8030, -54.5440, 'Centro-Oeste'),
('Caarapó',                'MS',-22.6330, -54.8190, 'Centro-Oeste'),
('Ponta Porã',             'MS',-22.5358, -55.7258, 'Centro-Oeste'),
('Naviraí',                'MS',-23.0617, -54.1906, 'Centro-Oeste'),
('Rio Verde',              'GO',-17.7983, -50.9239, 'Centro-Oeste'),
('Jataí',                  'GO',-17.8797, -51.7153, 'Centro-Oeste'),
('Mineiros',               'GO',-17.5689, -52.5503, 'Centro-Oeste'),
('Cristalina',             'GO',-16.7683, -47.6139, 'Centro-Oeste'),
('Luziânia',               'GO',-16.2528, -47.9503, 'Centro-Oeste'),
('Morrinhos',              'GO',-17.7322, -49.1031, 'Centro-Oeste'),
('Catalão',                'GO',-18.1661, -47.9458, 'Centro-Oeste'),
('Brasília',               'DF',-15.7801, -47.9292, 'Centro-Oeste'),
('Planaltina',             'DF',-15.6200, -47.6500, 'Centro-Oeste');

-- Sudeste
INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Ribeirão Preto',         'SP',-21.1775, -47.8103, 'Sudeste'),
('Sertãozinho',            'SP',-21.1378, -47.9892, 'Sudeste'),
('Jaboticabal',            'SP',-21.2553, -48.3228, 'Sudeste'),
('Barretos',               'SP',-20.5572, -48.5672, 'Sudeste'),
('Bebedouro',              'SP',-20.9486, -48.4789, 'Sudeste'),
('Araçatuba',              'SP',-21.2089, -50.4328, 'Sudeste'),
('Presidente Prudente',    'SP',-22.1208, -51.3886, 'Sudeste'),
('Botucatu',               'SP',-22.8856, -48.4444, 'Sudeste'),
('Itapeva',                'SP',-23.9819, -48.8764, 'Sudeste'),
('Ourinhos',               'SP',-22.9789, -49.8700, 'Sudeste'),
('Tupã',                   'SP',-21.9353, -50.5131, 'Sudeste'),
('Assis',                  'SP',-22.6614, -50.4128, 'Sudeste'),
('Marília',                'SP',-22.2139, -49.9461, 'Sudeste'),
('Franca',                 'SP',-20.5386, -47.4008, 'Sudeste'),
('São José do Rio Preto',  'SP',-20.8197, -49.3797, 'Sudeste'),
('Uberaba',                'MG',-19.7478, -47.9319, 'Sudeste'),
('Uberlândia',             'MG',-18.9186, -48.2772, 'Sudeste'),
('Patos de Minas',         'MG',-18.5786, -46.5186, 'Sudeste'),
('Patrocínio',             'MG',-18.9428, -46.9928, 'Sudeste'),
('Araxá',                  'MG',-19.5928, -46.9411, 'Sudeste'),
('Frutal',                 'MG',-20.0239, -48.9344, 'Sudeste'),
('Ituiutaba',              'MG',-18.9686, -49.4639, 'Sudeste'),
('Montes Claros',          'MG',-16.7286, -43.8639, 'Sudeste'),
('Janaúba',                'MG',-15.8028, -43.3086, 'Sudeste'),
('Januária',               'MG',-15.4886, -44.3619, 'Sudeste'),
('Três Corações',          'MG',-21.6928, -45.2558, 'Sudeste'),
('Lavras',                 'MG',-21.2428, -44.9994, 'Sudeste'),
('Campos dos Goytacazes',  'RJ',-21.7542, -41.3244, 'Sudeste'),
('Linhares',               'ES',-19.3958, -40.0644, 'Sudeste'),
('Cachoeiro de Itapemirim','ES',-20.8489, -41.1128, 'Sudeste'),
('Colatina',               'ES',-19.5394, -40.6303, 'Sudeste');

-- Sul
INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Cascavel',               'PR',-24.9558, -53.4553, 'Sul'),
('Toledo',                 'PR',-24.7253, -53.7428, 'Sul'),
('Maringá',                'PR',-23.4253, -51.9386, 'Sul'),
('Londrina',               'PR',-23.3044, -51.1694, 'Sul'),
('Ponta Grossa',           'PR',-25.0944, -50.1619, 'Sul'),
('Guarapuava',             'PR',-25.3953, -51.4594, 'Sul'),
('Francisco Beltrão',      'PR',-26.0783, -53.0561, 'Sul'),
('Campo Mourão',           'PR',-24.0453, -52.3828, 'Sul'),
('Palmas',                 'PR',-26.4883, -51.9911, 'Sul'),
('Umuarama',               'PR',-23.7661, -53.3253, 'Sul'),
('Cianorte',               'PR',-23.6608, -52.6044, 'Sul'),
('Chapecó',                'SC',-27.1006, -52.6156, 'Sul'),
('Lages',                  'SC',-27.8158, -50.3258, 'Sul'),
('Xanxerê',                'SC',-26.8769, -52.4039, 'Sul'),
('Campos Novos',           'SC',-27.4033, -51.2233, 'Sul'),
('Curitibanos',            'SC',-27.2822, -50.5844, 'Sul'),
('São Miguel do Oeste',    'SC',-26.7281, -53.5153, 'Sul'),
('Caçador',                'SC',-26.7747, -51.0144, 'Sul'),
('Joaçaba',                'SC',-27.1747, -51.5044, 'Sul'),
('Passo Fundo',            'RS',-28.2628, -52.4069, 'Sul'),
('Cruz Alta',              'RS',-28.6378, -53.6061, 'Sul'),
('Ijuí',                   'RS',-28.3878, -53.9144, 'Sul'),
('Santa Rosa',             'RS',-27.8703, -54.4817, 'Sul'),
('Não-Me-Toque',           'RS',-28.4558, -52.8228, 'Sul'),
('Carazinho',              'RS',-28.2844, -52.7878, 'Sul'),
('Tupanciretã',            'RS',-29.0828, -53.8428, 'Sul'),
('Pelotas',                'RS',-31.7719, -52.3425, 'Sul'),
('Bagé',                   'RS',-31.3308, -54.1061, 'Sul'),
('Alegrete',               'RS',-29.7828, -55.7908, 'Sul'),
('Cachoeira do Sul',       'RS',-30.0378, -52.8961, 'Sul'),
('Caxias do Sul',          'RS',-29.1678, -51.1794, 'Sul'),
('Bento Gonçalves',        'RS',-29.1703, -51.5189, 'Sul'),
('Vacaria',                'RS',-28.5128, -50.9344, 'Sul');

-- Norte
INSERT INTO municipios (nome, estado, lat, lon, regiao) VALUES
('Santarém',               'PA', -2.4444, -54.7083, 'Norte'),
('Paragominas',            'PA', -2.9958, -47.3483, 'Norte'),
('Redenção',               'PA', -8.0292, -49.9792, 'Norte'),
('Ulianópolis',            'PA', -3.7408, -47.4858, 'Norte'),
('Dom Eliseu',             'PA', -4.2817, -47.5631, 'Norte'),
('Novo Progresso',         'PA', -7.1283, -55.3806, 'Norte'),
('Itaituba',               'PA', -4.2758, -55.9836, 'Norte'),
('Pedro Afonso',           'TO', -8.9694, -48.1758, 'Norte'),
('Formoso do Araguaia',    'TO',-11.7983, -49.5283, 'Norte'),
('Lagoa da Confusão',      'TO',-10.7933, -49.6217, 'Norte'),
('Campos Lindos',          'TO', -7.9908, -46.6633, 'Norte'),
('Porto Nacional',         'TO',-10.7083, -48.4150, 'Norte'),
('Vilhena',                'RO',-12.7408, -60.1461, 'Norte'),
('Cacoal',                 'RO',-11.4383, -61.4483, 'Norte'),
('Ji-Paraná',              'RO',-10.8808, -61.9483, 'Norte'),
('Rolim de Moura',         'RO',-11.7283, -61.7783, 'Norte'),
('Humaitá',                'AM', -7.5083, -63.0183, 'Norte'),
('Manaus',                 'AM', -3.1019, -60.0250, 'Norte'),
('Boa Vista',              'RR',  2.8197, -60.6736, 'Norte'),
('Cantá',                  'RR',  2.6583, -60.5983, 'Norte'),
('Rio Branco',             'AC', -9.9753, -67.8100, 'Norte'),
('Cruzeiro do Sul',        'AC', -7.6322, -72.6736, 'Norte'),
('Macapá',                 'AP',  0.0349, -51.0694, 'Norte');

-- ============================================================
-- TABELA: pontos_monitorados
-- ============================================================
CREATE TABLE pontos_monitorados (
    id           TEXT PRIMARY KEY,
    nome         TEXT         NOT NULL,
    municipio_id INTEGER      REFERENCES municipios(id),
    lat          NUMERIC(9,6) NOT NULL,
    lon          NUMERIC(9,6) NOT NULL,
    municipio    TEXT,
    estado       CHAR(2),
    cultura_id   INTEGER      REFERENCES culturas(id),
    cultura      TEXT         NOT NULL,
    perfil_solo  JSONB,
    ativo        BOOLEAN      DEFAULT TRUE,
    criado_em    TIMESTAMP    DEFAULT NOW()
);

CREATE INDEX ON pontos_monitorados (municipio_id);
CREATE INDEX ON pontos_monitorados (cultura_id);
CREATE INDEX ON pontos_monitorados (estado);
CREATE INDEX ON pontos_monitorados (cultura);

-- ============================================================
-- TABELA: monitoramento
-- ============================================================
CREATE TABLE monitoramento (
    id               SERIAL PRIMARY KEY,
    ponto_id         TEXT         NOT NULL REFERENCES pontos_monitorados(id),
    coletado_em      TIMESTAMP    NOT NULL DEFAULT NOW(),
    classe_solo      TEXT,
    ordem_solo       TEXT,
    subordem_solo    TEXT,
    grande_grupo     TEXT,
    subgrupo         TEXT,
    temp_max         NUMERIC(5,2),
    temp_min         NUMERIC(5,2),
    precipitacao_mm  NUMERIC(7,2),
    umidade_pct      NUMERIC(5,2),
    vento_kmh        NUMERIC(5,2),
    eto_mm           NUMERIC(6,2),
    cobertura_nuvens NUMERIC(5,2),
    defensivos_json  JSONB,
    UNIQUE (ponto_id, coletado_em)
);

CREATE INDEX ON monitoramento (ponto_id);
CREATE INDEX ON monitoramento (coletado_em DESC);
CREATE INDEX ON monitoramento (ponto_id, coletado_em DESC);
CREATE INDEX ON monitoramento USING gin (defensivos_json);

-- ============================================================
-- TABELA: usuarios
-- ============================================================
CREATE TABLE usuarios (
    id           SERIAL PRIMARY KEY,
    nome         TEXT     NOT NULL,
    email        TEXT     NOT NULL UNIQUE,
    senha_hash   TEXT     NOT NULL,
    whatsapp     TEXT,
    telegram_id  TEXT,
    perfil       TEXT     DEFAULT 'agricultor',
    ativo        BOOLEAN  DEFAULT TRUE,
    criado_em    TIMESTAMP DEFAULT NOW(),
    ultimo_login TIMESTAMP
);

CREATE INDEX ON usuarios (email);

-- ============================================================
-- TABELA: usuarios_pontos
-- ============================================================
CREATE TABLE usuarios_pontos (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id)           ON DELETE CASCADE,
    ponto_id   TEXT    NOT NULL REFERENCES pontos_monitorados(id) ON DELETE CASCADE,
    notificar  BOOLEAN DEFAULT TRUE,
    PRIMARY KEY (usuario_id, ponto_id)
);

CREATE INDEX ON usuarios_pontos (ponto_id);

-- ============================================================
-- TABELA: alertas
-- ============================================================
CREATE TABLE alertas (
    id            SERIAL PRIMARY KEY,
    ponto_id      TEXT    NOT NULL REFERENCES pontos_monitorados(id),
    cultura       TEXT,
    tipo          TEXT    NOT NULL,
    severidade    TEXT    NOT NULL,
    mensagem      TEXT    NOT NULL,
    gerado_em     TIMESTAMP DEFAULT NOW(),
    notificado    BOOLEAN   DEFAULT FALSE,
    notificado_em TIMESTAMP
);

CREATE INDEX ON alertas (ponto_id, gerado_em DESC);
CREATE INDEX ON alertas (notificado) WHERE notificado = FALSE;
CREATE INDEX ON alertas (severidade);

-- ============================================================
-- PERMISSÕES — agro_app só lê e escreve, não altera estrutura
-- ============================================================
GRANT SELECT, INSERT, UPDATE ON
    culturas, municipios, pontos_monitorados,
    monitoramento, usuarios, usuarios_pontos, alertas
TO agro_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO agro_app;
GRANT SELECT ON ultima_coleta TO agro_app;
GRANT SELECT ON alertas_ativos TO agro_app;

-- ============================================================
-- VIEWS
-- ============================================================
CREATE VIEW ultima_coleta AS
SELECT DISTINCT ON (m.ponto_id)
    m.*,
    p.nome     AS ponto_nome,
    p.municipio,
    p.estado,
    p.cultura,
    p.lat,
    p.lon
FROM monitoramento m
JOIN pontos_monitorados p ON p.id = m.ponto_id
ORDER BY m.ponto_id, m.coletado_em DESC;

CREATE VIEW alertas_ativos AS
SELECT
    a.id       AS alerta_id,
    a.ponto_id,
    a.cultura,
    a.tipo,
    a.severidade,
    a.mensagem,
    a.gerado_em,
    u.id       AS usuario_id,
    u.nome     AS usuario_nome,
    u.email,
    u.whatsapp,
    u.telegram_id
FROM alertas a
JOIN usuarios_pontos up ON up.ponto_id = a.ponto_id AND up.notificar = TRUE
JOIN usuarios u         ON u.id = up.usuario_id AND u.ativo = TRUE
WHERE a.notificado = FALSE;

-- ============================================================
-- DADOS DE DESENVOLVIMENTO — remova antes de ir para produção
-- ============================================================
INSERT INTO pontos_monitorados
    (id, nome, municipio_id, lat, lon, municipio, estado, cultura_id, cultura, perfil_solo)
VALUES
(
    'pe-caruaru-milho', 'Caruaru — milho',
    (SELECT id FROM municipios WHERE nome='Caruaru'   AND estado='PE'),
    -8.2826, -35.9736, 'Caruaru',   'PE',
    (SELECT id FROM culturas WHERE nome='milho'),
    'milho',
    '{"textura":"argilosa","cor":"vermelho-amarelado","estrutura":"granular"}'
),
(
    'pe-petrolina-uva', 'Petrolina — uva',
    (SELECT id FROM municipios WHERE nome='Petrolina' AND estado='PE'),
    -9.3891, -40.5028, 'Petrolina', 'PE',
    (SELECT id FROM culturas WHERE nome='uva'),
    'uva',
    '{"textura":"arenosa","cor":"cinzento","estrutura":"fraca"}'
),
(
    'ba-juazeiro-feijao', 'Juazeiro — feijão',
    (SELECT id FROM municipios WHERE nome='Juazeiro'  AND estado='BA'),
    -9.4144, -40.5028, 'Juazeiro',  'BA',
    (SELECT id FROM culturas WHERE nome='feijao_caupi'),
    'feijao_caupi',
    '{"textura":"argilosa","cor":"bruno-avermelhado","estrutura":"blocos"}'
);
-- ============================================================
-- AgroMonitor — staging.sql
-- Tabela intermediária para ETL separado por API
-- Execute na VPS:
--   docker exec -i agro-postgres psql -U postgres -d agro < staging.sql
-- ============================================================

-- Tabela de staging — dados brutos antes da transformação
CREATE TABLE IF NOT EXISTS staging_clima (
    id          SERIAL PRIMARY KEY,
    ponto_id    TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS staging_defensivos (
    id          SERIAL PRIMARY KEY,
    cultura     TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS staging_solo (
    id          SERIAL PRIMARY KEY,
    ponto_id    TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

-- Índices para performance
CREATE INDEX IF NOT EXISTS idx_staging_clima_processado   ON staging_clima       (processado) WHERE processado = FALSE;
CREATE INDEX IF NOT EXISTS idx_staging_defensivos_processado ON staging_defensivos (processado) WHERE processado = FALSE;
CREATE INDEX IF NOT EXISTS idx_staging_solo_processado    ON staging_solo        (processado) WHERE processado = FALSE;
CREATE INDEX IF NOT EXISTS idx_staging_clima_ponto        ON staging_clima       (ponto_id);
CREATE INDEX IF NOT EXISTS idx_staging_defensivos_cultura ON staging_defensivos  (cultura);
CREATE INDEX IF NOT EXISTS idx_staging_solo_ponto         ON staging_solo        (ponto_id);

-- Permissões para agro_app
GRANT SELECT, INSERT, UPDATE, DELETE ON staging_clima        TO agro_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON staging_defensivos   TO agro_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON staging_solo         TO agro_app;
GRANT USAGE, SELECT ON SEQUENCE staging_clima_id_seq        TO agro_app;
GRANT USAGE, SELECT ON SEQUENCE staging_defensivos_id_seq   TO agro_app;
GRANT USAGE, SELECT ON SEQUENCE staging_solo_id_seq         TO agro_app;

-- Função para limpar staging antigo (roda após cada ciclo)
CREATE OR REPLACE FUNCTION limpar_staging() RETURNS void AS $$
BEGIN
    DELETE FROM staging_clima        WHERE coletado_em < NOW() - INTERVAL '2 days';
    DELETE FROM staging_defensivos   WHERE coletado_em < NOW() - INTERVAL '2 days';
    DELETE FROM staging_solo         WHERE coletado_em < NOW() - INTERVAL '2 days';
END;
$$ LANGUAGE plpgsql;

GRANT EXECUTE ON FUNCTION limpar_staging() TO agro_app;