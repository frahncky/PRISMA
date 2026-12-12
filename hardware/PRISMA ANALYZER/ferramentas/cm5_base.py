"""Base CM5, rev E inicial: pinagem do símbolo e footprint CM5IO rev 2.

Captura inicial para desenvolvimento. A alimentação de bateria e o roteamento
de alta velocidade ainda não estão concluídos.
"""
from pathlib import Path
import re
import shutil

import sch_lib as s

REF = Path(__file__).resolve().parent.parent / 'referencias/cm5io/rev2'
MODULE = 'ComputeModule5-CM5'
FP = 'CM5IO:Raspberry-Pi-5-Compute-Module'


def install_libraries(out):
    """Copia a biblioteca oficial sem mudar a referência original."""
    out = Path(out).resolve().parent
    shutil.copyfile(REF / 'CM5IO.kicad_sym', out / 'CM5IO.kicad_sym')
    shutil.copytree(REF / 'CM5IO.pretty', out / 'CM5IO.pretty', dirs_exist_ok=True)
    shutil.copytree(REF / 'CM5IO.3dshapes', out / 'CM5IO.3dshapes', dirs_exist_ok=True)
    for kind in ('sym', 'fp'):
        file = out / f'{kind}-lib-table'
        text = file.read_text(encoding='utf-8')
        uri = '${KIPRJMOD}/CM5IO.kicad_sym' if kind == 'sym' else '${KIPRJMOD}/CM5IO.pretty'
        text = text.rstrip()[:-1] + f'\n  (lib (name "CM5IO")(type "KiCad")(uri "{uri}")(options "")(descr "Referencia oficial CM5IO rev 2"))\n)\n'
        file.write_text(text, encoding='utf-8')


def capture():
    s._libcache['CM5IO'] = (REF / 'CM5IO.kicad_sym').read_text(encoding='utf-8')
    old_ok = s.fp_ok
    s.fp_ok = lambda fp: (fp.startswith('CM5IO:') and
                         (REF / 'CM5IO.pretty' / (fp.split(':')[1] + '.kicad_mod')).exists()) or old_ok(fp)
    symbol = s.flat_sym('CM5IO', MODULE)
    pins = s.pins_of(symbol)
    # Omitidos explicitamente nesta captura inicial: Ethernet, HDMI, PCIe,
    # USB3 e SD externo. Esta base exige um CM5 com eMMC (não Lite).
    nets = {p['num']: ('GND' if p['name'] == 'GND' else 'NC') for p in pins}
    for pin in ('77', '79', '81', '83', '85', '87'):
        nets[pin] = '+5V'
    nets.update({
        '78': 'PI_3V3', '84': 'PI_3V3', '86': 'PI_3V3',
        '54': 'PI_EN', '34': 'PI_BOOT', '55': 'PI_TXD', '51': 'PI_RXD',
        '49': 'BCLK', '26': 'LRCLK', '25': 'I2S_DIN',
        '27': 'I2S_DOUT', '29': 'AMP_SD',
        '92': 'CM5_PWR_BUT', '93': 'CM5_nRPIBOOT',
        '94': 'USB_CC1', '96': 'USB_CC2',
        '103': 'USB_D_N', '105': 'USB_D_P',
        '56': 'DSI_SCL', '58': 'DSI_SDA',
        '175': 'DSI_D0_N', '177': 'DSI_D0_P',
        '181': 'DSI_D1_N', '183': 'DSI_D1_P',
        '187': 'DSI_C_N', '189': 'DSI_C_P',
        '193': 'DSI_D2_N', '195': 'DSI_D2_P',
        '194': 'DSI_D3_N', '196': 'DSI_D3_P',
        '16': 'FAN_TACHO', '19': 'FAN_PWM',
    })
    s.text('11 · Compute Module 5 — base inicial, com eMMC', 25.4, 520.7, 1.8, True)
    for unit, x in ((1, 152.4), (2, 355.6)):
        children = [s.block(symbol, m.start()) for m in
                    re.finditer(r'\(symbol "[^"\n]+_(\d+)_\d+"', symbol)
                    if int(m.group(1)) in (0, unit)]
        selected = {p['num']: nets[p['num']] for p in s.pins_of('\n'.join(children))}
        s.place('CM5IO', MODULE, 'U15', 'CM5 com eMMC (capacidade a definir)',
                x, 652.78, selected, FP, unit=unit)

    # Pinagem do conector DSI1 extraída do J16 da PCB de referência oficial.
    dsi = {str(p): 'GND' for p in (1, 4, 7, 10, 13, 16, 19)}
    dsi.update({'2': 'DSI_D0_N', '3': 'DSI_D0_P', '5': 'DSI_D1_N',
                '6': 'DSI_D1_P', '8': 'DSI_C_N', '9': 'DSI_C_P',
                '11': 'DSI_D2_N', '12': 'DSI_D2_P', '14': 'DSI_D3_N',
                '15': 'DSI_D3_P', '17': 'NC', '18': 'NC',
                '20': 'DSI_SCL', '21': 'DSI_SDA', '22': 'PI_3V3'})
    s.place('Connector', 'Conn_01x22_Socket', 'J13', 'DSI1 — Touch Display 2',
            508, 599.44, dsi, 'CM5IO:Hirose_FH12-22S-0.5SH_1x22-1MP_P0.50mm_Horizontal')
    # USB-C de recuperação: placa alimentada separadamente pelo J15 neste
    # estágio. VBUS não é ligado diretamente ao sistema para evitar retorno.
    st = s.flat_sym('Connector', 'USB_C_Receptacle_USB2.0_16P')
    usb = {p['num']: 'NC' for p in s.pins_of(st)}
    for p in s.pins_of(st):
        usb[p['num']] = {'GND': 'GND', 'SHIELD': 'GND', 'VBUS': 'USB_VBUS',
                         'D+': 'USB_D_P', 'D-': 'USB_D_N',
                         'CC1': 'USB_CC1', 'CC2': 'USB_CC2'}.get(p['name'], 'NC')
    s.place('Connector', 'USB_C_Receptacle_USB2.0_16P', 'J14', 'USB-C recuperação (não alimenta a placa)',
            599.44, 576.58, usb,
            'Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal')
    s.place('Connector_Generic', 'Conn_01x02', 'J15', '5 V bancada — bateria ainda não implementada',
            688.34, 551.18, {'1': '+5V', '2': 'GND'},
            'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal')
    s.place('Switch', 'SW_Push', 'SW3', 'CM5 ligar/desligar', 551.18, 685.8,
            {'1': 'CM5_PWR_BUT', '2': 'GND'}, 'Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2')
    s.place('Connector_Generic', 'Conn_01x02', 'JP1', 'nRPIBOOT: fechar para recuperação',
            622.3, 685.8, {'1': 'CM5_nRPIBOOT', '2': 'GND'},
            'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical')
    s.place('Connector_Generic', 'Conn_01x04', 'J16', 'Ventilador (5 V contínuo neste estudo)',
            688.34, 607.06, {'1': '+5V', '2': 'FAN_PWM', '3': 'GND', '4': 'FAN_TACHO'},
            'Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical')
    s.place('Connector', 'TestPoint', 'TP2', 'VBUS USB (isolado de +5V)',
            652.78, 624.84, {'1': 'USB_VBUS'}, 'TestPoint:TestPoint_Pad_D1.5mm')
    s.C('100uF 10V (a dimensionar)', '+5V', 'GND', 721.36, 548.64, s.C0805)
    # Proteção de dados USB com clamp no VBUS do próprio cabo, separado dos 5 V
    # do sistema. Os dois pads de cada canal são conectados na mesma rede.
    s.place('Power_Protection', 'USBLC6-2SC6', 'U16', 'USBLC6-2SC6',
            744.22, 607.06,
            {'1': 'USB_D_P', '6': 'USB_D_P', '3': 'USB_D_N', '4': 'USB_D_N',
             '2': 'GND', '5': 'USB_VBUS'})
    s.C('100nF 16V', 'USB_VBUS', 'GND', 774.7, 607.06)
    # Dez sinais MIPI + I2C da tela. Arrays bidirecionais de 0,25 pF típicos,
    # sem ligação a uma alimentação que possa retornar corrente ao CM5.
    groups = [
        ('DSI_D0_N', 'DSI_D0_P', 'DSI_D1_N', 'DSI_D1_P'),
        ('DSI_C_N', 'DSI_C_P', 'DSI_D2_N', 'DSI_D2_P'),
        ('DSI_D3_N', 'DSI_D3_P', 'DSI_SCL', 'DSI_SDA'),
    ]
    for k, signals in enumerate(groups):
        protection = dict(zip(('1', '2', '4', '5'), signals))
        protection.update({'3': 'GND', '8': 'GND', '6': 'NC', '7': 'NC', '9': 'NC', '10': 'NC'})
        s.place('Power_Protection', 'TPD4E02B04DQA', f'U{17+k}', 'TPD4E02B04DQA',
                744.22 + 60.96 * k, 698.5, protection)
    s.text('CAPTURA INICIAL: fonte regulada de bancada no J15. Carregador, proteção da bateria e seleção de fontes pendentes.\n'
           'USB-C somente dados/recuperação; não alimenta o sistema nesta etapa. CM5 com eMMC obrigatório.\n'
           'DSI: conferir cabo/orientação e software da tela. USB 90 ohms e DSI 100 ohms diferenciais: sem roteamento ainda.',
           25.4, 784.86)
